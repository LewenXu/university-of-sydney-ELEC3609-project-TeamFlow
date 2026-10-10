from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

from .auth_utils import get_token_session


class _CSRFCheck(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return reason


def enforce_csrf(request):
    check = _CSRFCheck(lambda req: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF verification failed: {reason}")


class SessionJWTAuthentication(JWTAuthentication):
    """Require an unrevoked, server-side session for Bearer JWTs."""

    def get_user(self, validated_token):
        try:
            get_token_session(validated_token)
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc
        return super().get_user(validated_token)


class JWTCookieAuthentication(SessionJWTAuthentication):
    """Reads JWT access tokens from an HttpOnly cookie.

    Explicit Bearer authentication takes precedence over ambient cookies.
    Unsafe cookie-authenticated requests must also pass Django's CSRF check.
    """

    def authenticate(self, request):
        if self.get_header(request) is not None:
            return None
        raw_token = request.COOKIES.get("access_token")
        if not raw_token:
            return None
        if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            enforce_csrf(request)
        validated_token = self.get_validated_token(raw_token)
        return self.get_user(validated_token), validated_token
