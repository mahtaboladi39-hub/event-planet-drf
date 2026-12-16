from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from core.models import Event, User


def require_role(request, role):
    if request.user.role != role:
        return Response(
            {"detail": "You do not have permission to use this endpoint."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


def owned_event(request, event_id):
    return get_object_or_404(Event, pk=event_id, organizer=request.user)


def require_organizer(request):
    return require_role(request, User.Role.ORGANIZER)


def require_participant(request):
    return require_role(request, User.Role.PARTICIPANT)
