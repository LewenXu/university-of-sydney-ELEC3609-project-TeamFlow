"""Translate expected Django validation errors into API responses."""

from rest_framework import status
from rest_framework.response import Response


def validation_error_response(error):
    if hasattr(error, "message_dict"):
        return Response(
            error.message_dict,
            status=status.HTTP_400_BAD_REQUEST,
        )
    messages = getattr(error, "messages", [str(error)])
    return Response(
        {"detail": messages[0]},
        status=status.HTTP_400_BAD_REQUEST,
    )
