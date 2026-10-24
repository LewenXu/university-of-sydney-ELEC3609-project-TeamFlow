"""Managers views for the administrator application."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.errors import validation_error_response
from core.audit import audit
from core.models import ManagerProfile, Team
from core.permissions import IsPlatformAdmin
from core.serializers.fields import parse_positive_integer, validate_object_payload
from core.serializers.managers import ManagerSerializer
from core.services import LeagueService


class AdminManagerListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        managers = ManagerProfile.objects.select_related("user", "team")
        return Response(
            ManagerSerializer(
                managers,
                many=True,
                context={"request": request},
            ).data
        )


class AdminManagerAssignmentView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, manager_id):
        validate_object_payload(request.data)
        manager = ManagerProfile.objects.filter(pk=manager_id).first()
        if not manager:
            return Response(
                {"detail": "Manager not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        action = request.data.get("action", "assign")
        try:
            with transaction.atomic():
                if action == "withdraw":
                    LeagueService.withdraw_manager(manager)
                    audit(
                        request,
                        "ADMIN_MANAGER_WITHDRAW",
                        "MANAGER",
                        manager.id,
                    )
                elif action in ["assign", "replace"]:
                    team_id = parse_positive_integer(
                        request.data.get("team_id"),
                        field_name="team_id",
                    )
                    team = Team.objects.filter(pk=team_id).first()
                    if not team:
                        return Response(
                            {"detail": "Team not found."},
                            status=status.HTTP_404_NOT_FOUND,
                        )
                    if action == "replace":
                        LeagueService.replace_team_manager(manager, team)
                    else:
                        LeagueService.assign_manager_to_team(manager, team)
                    audit(
                        request,
                        (
                            "ADMIN_MANAGER_REPLACE"
                            if action == "replace"
                            else "ADMIN_MANAGER_ASSIGN"
                        ),
                        "MANAGER",
                        manager.id,
                        team_id=team.id,
                    )
                else:
                    return Response(
                        {"detail": "Unsupported action."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "An appointment changed concurrently. "
                        "Refresh before trying again."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )
        manager.refresh_from_db()
        return Response(
            ManagerSerializer(
                manager,
                context={"request": request},
            ).data
        )
