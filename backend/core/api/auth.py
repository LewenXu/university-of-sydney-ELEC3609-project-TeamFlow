"""HTTP login completion shared by public and administrator entry points."""

from django.utils import timezone
from rest_framework.response import Response

from core.auth_utils import set_auth_cookies
from core.serializers.users import UserSerializer


def login_response(user):
    """Issue cookies after the caller has checked its entry-point permissions.

    TokenError deliberately propagates so each endpoint keeps its existing
    inactive-account response and never records a successful login on failure.
    """
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    response = Response(UserSerializer(user).data)
    set_auth_cookies(response, user)
    return response
