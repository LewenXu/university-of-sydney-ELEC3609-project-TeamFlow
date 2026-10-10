from django.utils import timezone
from django.views.generic import TemplateView

from .models import Announcement, Player, Team


class ServiceIndexView(TemplateView):
    """Human-readable index for TeamFlow's machine-facing services."""

    template_name = "core/service_index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "generated_at": timezone.now(),
                "stats": {
                    "teams": Team.objects.count(),
                    "players": Player.objects.count(),
                    "announcements": Announcement.objects.filter(
                        status=Announcement.Status.PUBLISHED,
                    ).count(),
                },
            }
        )
        return context
