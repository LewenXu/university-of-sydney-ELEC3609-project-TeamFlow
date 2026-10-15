from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import (
    datetime_from_epoch,
    get_md5_hash_password,
)

from .models import AuditLog, CustomUser, ManagerProfile


ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"
SESSION_CLAIM = "sid"
SESSION_PREFIX = "session:"

LOGIN_IDENTIFIER_MAX_LENGTH = 256
LOGIN_PASSWORD_MAX_LENGTH = 4096
MAX_LEGACY_MANAGER_ID = 2**63 - 1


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


def resolve_login_user(identifier):
    if (
        not isinstance(identifier, str)
        or len(identifier) > LOGIN_IDENTIFIER_MAX_LENGTH
    ):
        return None

    value = identifier.strip()
    if not value:
        return None

    # Only ASCII decimal strings are treated as legacy manager IDs.
    # Other identifiers can still match a username or email.
    if value.isascii() and value.isdecimal():
        manager_id = int(value)
        if manager_id <= MAX_LEGACY_MANAGER_ID:
            profile = (
                ManagerProfile.objects.select_related("user")
                .filter(legacy_manager_id=manager_id)
                .first()
            )
            if profile:
                return profile.user

    # Match Django's normalization when creating usernames.
    normalized_username = CustomUser.normalize_username(value)
    return CustomUser.objects.filter(
        Q(email__iexact=value)
        | Q(username__iexact=normalized_username)
    ).first()


@transaction.atomic
def authenticate_identifier(identifier, password):
    if (
        not isinstance(password, str)
        or not password
        or len(password) > LOGIN_PASSWORD_MAX_LENGTH
    ):
        return None, "invalid"

    user = resolve_login_user(identifier)
    if not user:
        return None, "invalid"

    # Serialize counter updates so concurrent failures cannot overwrite
    # one another and evade the five-attempt lockout threshold.
    user = CustomUser.objects.select_for_update().get(pk=user.pk)
    now = timezone.now()
    if user.locked_until and user.locked_until > now:
        return None, "locked"

    authenticated = authenticate(username=user.email, password=password)

    # Django rejects inactive accounts. Return a password-verified inactive
    # user so the login views can report 403 without counting a valid
    # password as a failure.
    if (
        authenticated is None
        and not user.is_active
        and user.check_password(password)
    ):
        authenticated = user

    if authenticated:
        if user.failed_login_attempts or user.locked_until:
            user.failed_login_attempts = 0
            user.locked_until = None
            user.save(update_fields=[
                "failed_login_attempts",
                "locked_until",
            ])
        return authenticated, None

    user.failed_login_attempts += 1
    if user.failed_login_attempts >= 5:
        user.locked_until = now + timedelta(minutes=15)
        user.failed_login_attempts = 0
    user.save(update_fields=["failed_login_attempts", "locked_until"])
    return None, "invalid"


@transaction.atomic
def set_auth_cookies(response, user):
    # One persistent anchor identifies each login independently of refresh
    # token rotation. Blacklisting the anchor revokes that entire session.
    user = CustomUser.objects.select_for_update().get(pk=user.pk)
    if not user.is_active:
        raise TokenError("This account is inactive.")

    refresh = RefreshToken.for_user(user)
    refresh[SESSION_CLAIM] = SESSION_PREFIX + uuid4().hex
    OutstandingToken.objects.create(
        user=user,
        jti=refresh[SESSION_CLAIM],
        token="",
        created_at=timezone.now(),
        expires_at=datetime_from_epoch(refresh["exp"]),
    )
    OutstandingToken.objects.filter(
        jti=refresh[api_settings.JTI_CLAIM],
    ).update(token=str(refresh))
    set_token_cookies(
        response,
        str(refresh.access_token),
        str(refresh),
    )
    return refresh


def get_token_session(token, *, for_update=False):
    """Validate a signed token's login session and revocation state."""
    session_id = token.get(SESSION_CLAIM)
    if (
        not isinstance(session_id, str)
        or not session_id.startswith(SESSION_PREFIX)
    ):
        raise TokenError("This session requires a new login.")

    queryset = OutstandingToken.objects
    if for_update:
        queryset = queryset.select_for_update()

    try:
        session = queryset.get(
            jti=session_id,
            user_id=token.get(api_settings.USER_ID_CLAIM),
        )
    except (OutstandingToken.DoesNotExist, TypeError, ValueError) as exc:
        raise TokenError("This session is invalid.") from exc

    if (
        session.expires_at <= timezone.now()
        or BlacklistedToken.objects.filter(token=session).exists()
    ):
        raise TokenError("This session has ended. Please sign in again.")
    return session


@transaction.atomic
def rotate_session_tokens(raw_refresh):
    refresh = RefreshToken(raw_refresh)
    try:
        user = CustomUser.objects.select_for_update().filter(
            pk=refresh.get(api_settings.USER_ID_CLAIM),
            is_active=True,
        ).first()
    except (TypeError, ValueError) as exc:
        raise TokenError("This account is invalid.") from exc

    if not user:
        raise TokenError("This account is inactive or no longer exists.")

    # Refresh and logout lock the same anchor. Recheck the refresh
    # blacklist after locking to reject concurrent replay.
    session = get_token_session(refresh, for_update=True)
    refresh.check_blacklist()

    if (
        api_settings.CHECK_REVOKE_TOKEN
        and refresh.get(api_settings.REVOKE_TOKEN_CLAIM)
        != get_md5_hash_password(user.password)
    ):
        raise TokenError("The password has changed. Please sign in again.")

    if api_settings.ROTATE_REFRESH_TOKENS:
        if api_settings.BLACKLIST_AFTER_ROTATION:
            refresh.blacklist()
        refresh.set_jti()
        refresh.set_exp()
        refresh.set_iat()
        refresh.outstand()
        session.expires_at = datetime_from_epoch(refresh["exp"])
        session.save(update_fields=["expires_at"])

    return str(refresh.access_token), str(refresh)


@transaction.atomic
def revoke_token_session(token):
    # User -> session is also the lock order used by deactivation.
    try:
        actor = CustomUser.objects.select_for_update().filter(
            pk=token.get(api_settings.USER_ID_CLAIM),
        ).first()
    except (TypeError, ValueError) as exc:
        raise TokenError("This account is invalid.") from exc

    session = get_token_session(token, for_update=True)
    BlacklistedToken.objects.get_or_create(token=session)
    return actor


@transaction.atomic
def revoke_user_sessions(user):
    """Permanently revoke every login when an account is deactivated."""
    CustomUser.objects.select_for_update().get(pk=user.pk)
    sessions = OutstandingToken.objects.select_for_update().filter(
        user=user,
        jti__startswith=SESSION_PREFIX,
        expires_at__gt=timezone.now(),
    )
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=session) for session in sessions],
        ignore_conflicts=True,
    )


def set_token_cookies(response, access_token, refresh_token=None):
    cookie_options = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": "Lax",
        "path": "/",
    }
    response.set_cookie(
        ACCESS_COOKIE,
        str(access_token),
        max_age=int(
            settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()
        ),
        **cookie_options,
    )
    if refresh_token:
        response.set_cookie(
            REFRESH_COOKIE,
            str(refresh_token),
            max_age=int(
                settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()
            ),
            **cookie_options,
        )


def clear_auth_cookies(response):
    response.delete_cookie(
        ACCESS_COOKIE,
        path="/",
        samesite="Lax",
    )
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/",
        samesite="Lax",
    )