"""Record application actions independently of authentication/token handling."""

from .models import AuditLog


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.META.get("REMOTE_ADDR")


def audit(
    request,
    action,
    entity_type,
    entity_id="",
    actor_override=None,
    **details,
):
    user = actor_override
    if user is None:
        user = (
            request.user
            if getattr(request, "user", None)
            and request.user.is_authenticated
            else None
        )
    return AuditLog.objects.create(
        actor=user,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        details=details,
        ip_address=client_ip(request),
    )
