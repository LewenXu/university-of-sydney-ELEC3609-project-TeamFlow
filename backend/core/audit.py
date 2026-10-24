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


# Audit only public editable values; never copy credentials or request bodies.
EDITABLE_AUDIT_FIELDS = {
    'CustomUser': ('username', 'email', 'first_name', 'last_name', 'phone_number', 'avatar_color', 'role', 'is_active', 'legacy_manager_id'),
    'Player': ('first_name', 'last_name', 'position', 'jersey_number', 'team', 'status'),
    'Team': ('local_name', 'team_name', 'slug', 'description', 'founded_year', 'status', 'accent_color'),
    'Announcement': ('title', 'body', 'status'),
}


def edit_snapshot(instance):
    values = {}
    for field in EDITABLE_AUDIT_FIELDS.get(type(instance).__name__, ()):
        if field == 'legacy_manager_id':
            profile = getattr(instance, 'manager_profile', None)
            value = profile.legacy_manager_id if profile else None
        else:
            value = getattr(instance, field)
            display = getattr(instance, f'get_{field}_display', None)
            if display:
                value = display()
            elif hasattr(value, 'pk'):
                value = {'id': value.pk, 'label': str(value)}
        values[field] = value
    return values


def edit_changes(before, instance):
    after = edit_snapshot(instance)
    return {field: {'before': value, 'after': after[field]}
            for field, value in before.items() if value != after[field]}
