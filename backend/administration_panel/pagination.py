"""Bounded pagination used by administrator resource lists."""

from django.core.paginator import Paginator
from rest_framework.response import Response


def paginated_response(
    request,
    queryset,
    serializer_class,
    *,
    context=None,
    default_size=10,
):
    try:
        page_number = max(
            1,
            int(request.query_params.get("page", 1)),
        )
        page_size = min(
            100,
            max(
                5,
                int(request.query_params.get("page_size", default_size)),
            ),
        )
    except (TypeError, ValueError):
        page_number, page_size = 1, default_size

    paginator = Paginator(queryset, page_size)
    page = paginator.get_page(page_number)
    serializer = serializer_class(
        page.object_list,
        many=True,
        context=context or {"request": request},
    )
    return Response({
        "results": serializer.data,
        "count": paginator.count,
        "page": page.number,
        "page_size": page_size,
        "total_pages": max(1, paginator.num_pages),
        "has_next": page.has_next(),
        "has_previous": page.has_previous(),
    })
