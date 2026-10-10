from xml.etree import ElementTree as ET

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import Player, Team


SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
TEAMFLOW_NS = "https://teamflow.local/services/league"
ET.register_namespace("soap", SOAP_NS)
ET.register_namespace("tf", TEAMFLOW_NS)


def _league_element():
    league = ET.Element("league", {"generatedBy": "TeamFlow 2.0"})
    teams = Team.objects.select_related("manager_profile__user").prefetch_related(
        "players", "active_slots__player"
    )
    for team in teams:
        team_node = ET.SubElement(
            league,
            "team",
            {
                "id": str(team.id),
                "slug": team.slug,
                "status": Team.Status(team.status).name,
                "localName": team.local_name,
                "name": team.team_name,
            },
        )
        profile = getattr(team, "manager_profile", None)
        if profile:
            manager_node = ET.SubElement(team_node, "manager", {"legacyId": str(profile.legacy_manager_id)})
            manager_node.text = profile.user.display_name
        active = ET.SubElement(team_node, "activeTeam")
        active_by_slot = {slot.slot_number: slot for slot in team.active_slots.all()}
        for number in range(1, 6):
            slot_node = ET.SubElement(active, "slot", {"number": str(number)})
            slot = active_by_slot.get(number)
            if slot:
                player_node = ET.SubElement(
                    slot_node,
                    "player",
                    {"id": str(slot.player_id), "position": str(slot.player.position)},
                )
                player_node.text = str(slot.player)
        waitlist = ET.SubElement(team_node, "waitlist")
        active_ids = {slot.player_id for slot in team.active_slots.all()}
        for player in team.players.all():
            if player.id in active_ids:
                continue
            node = ET.SubElement(
                waitlist,
                "player",
                {"id": str(player.id), "position": str(player.position), "status": Player.Status(player.status_id).name},
            )
            node.text = str(player)
    return league


@require_http_methods(["GET"])
def league_xml(request):
    payload = ET.tostring(_league_element(), encoding="utf-8", xml_declaration=True)
    return HttpResponse(payload, content_type="application/xml; charset=utf-8")


@csrf_exempt
@require_http_methods(["GET", "POST"])
def league_soap(request):
    envelope = ET.Element(ET.QName(SOAP_NS, "Envelope"))
    body = ET.SubElement(envelope, ET.QName(SOAP_NS, "Body"))
    response = ET.SubElement(body, ET.QName(TEAMFLOW_NS, "GetLeagueSnapshotResponse"))
    response.append(_league_element())
    payload = ET.tostring(envelope, encoding="utf-8", xml_declaration=True)
    return HttpResponse(payload, content_type="application/soap+xml; charset=utf-8")
