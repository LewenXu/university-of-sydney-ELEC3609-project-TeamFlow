"""Audit views for the administrator application."""

from django.db.models import Q
from rest_framework.views import APIView

from administration_panel.pagination import paginated_response
from core.models import AuditLog
from core.permissions import IsPlatformAdmin
from core.serializers.audit import AuditLogSerializer


class AdminAuditListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = AuditLog.objects.select_related("actor")
        query = request.query_params.get("q", "").strip()
        action = request.query_params.get("action", "").strip()
        if query:
            queryset = queryset.filter(
                Q(actor__username__icontains=query)
                | Q(actor__email__icontains=query)
                | Q(entity_type__icontains=query)
                | Q(entity_id__icontains=query)
            )
        if action:
            queryset = queryset.filter(action__icontains=action)
        return paginated_response(
            request,
            queryset,
            AuditLogSerializer,
            default_size=20,
        )
