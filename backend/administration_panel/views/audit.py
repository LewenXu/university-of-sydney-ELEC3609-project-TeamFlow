"""Audit views and scoped CSV downloads for administrators."""

from django.core.paginator import Paginator
from django.db.models import Max, Q
from django.http import StreamingHttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from administration_panel.audit_csv import audit_csv_rows
from administration_panel.pagination import paginated_response
from core.models import AuditLog
from core.permissions import IsPlatformAdmin
from core.serializers.audit import AuditLogSerializer


def audit_queryset(request, *, filtered=True):
    queryset = AuditLog.objects.select_related('actor').order_by('-created_at', '-id')
    if filtered:
        query = request.query_params.get('q', '').strip()
        action = request.query_params.get('action', '').strip()
        if query:
            queryset = queryset.filter(
                Q(actor__username__icontains=query)
                | Q(actor__email__icontains=query)
                | Q(entity_type__icontains=query)
                | Q(entity_id__icontains=query)
            )
        if action:
            queryset = queryset.filter(action__icontains=action)
    return queryset


class AdminAuditListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        return paginated_response(request, audit_queryset(request), AuditLogSerializer, default_size=20)


class AdminAuditExportView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        scope = request.query_params.get('scope', 'all')
        if scope not in ('all', 'filtered', 'page'):
            raise ValidationError({'scope': 'Choose all, filtered or page.'})
        cutoff = AuditLog.objects.aggregate(last_id=Max('id'))['last_id'] or 0
        queryset = audit_queryset(request, filtered=scope != 'all').filter(id__lte=cutoff)
        if scope == 'page':
            try:
                page = max(1, int(request.query_params.get('page', 1)))
                size = min(100, max(5, int(request.query_params.get('page_size', 20))))
            except (TypeError, ValueError):
                page, size = 1, 20
            queryset = Paginator(queryset, size).get_page(page).object_list
        response = StreamingHttpResponse(
            audit_csv_rows(queryset), content_type='text/csv; charset=utf-8',
        )
        response['Content-Disposition'] = f'attachment; filename="teamflow-audit-{scope}.csv"'
        response['Cache-Control'] = 'no-store'
        return response
