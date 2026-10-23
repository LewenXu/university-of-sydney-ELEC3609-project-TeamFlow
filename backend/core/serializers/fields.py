"""Fields serializers for the league application."""

from collections.abc import Mapping

from django.contrib.auth.validators import UnicodeUsernameValidator
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from core.models import CustomUser


MAX_DATABASE_ID = (1 << 63) - 1


def parse_positive_integer(value, *, field_name, maximum=MAX_DATABASE_ID):
    """Accept bounded positive integers and ASCII decimal strings."""
    message = f"Enter an integer between 1 and {maximum}."

    if isinstance(value, bool):
        raise serializers.ValidationError({field_name: [message]})

    if isinstance(value, int):
        number = value
    elif (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and value.isascii()
        and value.isdecimal()
    ):
        number = int(value)
    else:
        raise serializers.ValidationError({field_name: [message]})

    if not 1 <= number <= maximum:
        raise serializers.ValidationError({field_name: [message]})

    return number


class ObjectRequestSerializer(serializers.Serializer):
    """Validate an object body without discarding its existing fields."""

    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise serializers.ValidationError({
                "non_field_errors": [
                    "Request body must be a JSON object.",
                ],
            })

        return data


def validate_object_payload(data):
    serializer = ObjectRequestSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class StrictLoginStringField(serializers.CharField):
    """Reject non-string credentials instead of coercing JSON numbers."""

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")

        if self.max_length is not None and len(data) > self.max_length:
            self.fail("max_length", max_length=self.max_length)

        return super().to_internal_value(data)


class EnumNameField(serializers.Field):
    """Keep readable REST values while persisting the SRS integer codes."""

    def __init__(self, enum, *, use_label=False, **kwargs):
        self.enum = enum
        self.use_label = use_label
        super().__init__(**kwargs)

    def to_representation(self, value):
        choice = self.enum(value)
        return choice.label if self.use_label else choice.name

    def to_internal_value(self, value):
        if isinstance(value, bool):
            raise serializers.ValidationError("Select a valid option.")

        for choice in self.enum:
            symbol = choice.label if self.use_label else choice.name

            if value == symbol or (
                isinstance(value, int) and value == choice.value
            ):
                return choice.value

        raise serializers.ValidationError("Select a valid option.")


class NormalizedUsernameField(serializers.CharField):
    """Validate the canonical username that will actually be stored."""

    def __init__(self, **kwargs):
        super().__init__(
            max_length=150,
            allow_blank=False,
            trim_whitespace=True,
            validators=[
                UnicodeUsernameValidator(),
                UniqueValidator(
                    queryset=CustomUser.objects.all(),
                    lookup="iexact",
                    message="A user with this username already exists.",
                ),
            ],
            **kwargs,
        )

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")

        if len(data) > self.max_length:
            self.fail("max_length", max_length=self.max_length)

        normalized = CustomUser.normalize_username(data).strip()

        return super().to_internal_value(normalized)
