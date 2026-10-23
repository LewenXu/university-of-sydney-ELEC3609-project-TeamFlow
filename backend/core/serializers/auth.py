"""Auth serializers for the league application."""

from rest_framework import serializers

from core.auth_utils import LOGIN_IDENTIFIER_MAX_LENGTH, LOGIN_PASSWORD_MAX_LENGTH
from core.serializers.fields import StrictLoginStringField


class LoginSerializer(serializers.Serializer):
    identifier = StrictLoginStringField(
        max_length=LOGIN_IDENTIFIER_MAX_LENGTH,
        allow_blank=False,
        trim_whitespace=True,
    )
    password = StrictLoginStringField(
        max_length=LOGIN_PASSWORD_MAX_LENGTH,
        allow_blank=False,
        trim_whitespace=False,
        write_only=True,
    )
