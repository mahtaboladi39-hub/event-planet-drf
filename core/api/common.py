from django.shortcuts import get_object_or_404
from rest_framework.permissions import BasePermission
from core.models import Event, User


class IsOrganizer(BasePermission):
    message = "An organizer account is required."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.can_organize_events


class IsParticipant(BasePermission):
    message = "A participant account is required."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == User.Role.PARTICIPANT


def owned_event(request, event_id):
    return get_object_or_404(Event, pk=event_id, organizer=request.user)
