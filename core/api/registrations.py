from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.common import require_participant
from core.models import Event, Registration
from core.serializers import RegistrationSerializer


class RegistrationCreateView(APIView):
    def post(self, request, event_id):
        denied = require_participant(request)
        if denied:
            return denied
        try:
            with transaction.atomic():
                event = get_object_or_404(Event.objects.select_for_update(), pk=event_id)
                if event.status != Event.Status.PUBLISHED:
                    return Response({"detail": "Only published events accept registrations."}, status=status.HTTP_400_BAD_REQUEST)
                existing = Registration.objects.filter(event=event, participant=request.user).first()
                if existing and existing.status == Registration.Status.REGISTERED:
                    return Response({"detail": "You are already registered for this event."}, status=status.HTTP_400_BAD_REQUEST)
                active_count = Registration.objects.filter(
                    event=event,
                    status=Registration.Status.REGISTERED,
                ).count()
                if active_count >= event.capacity:
                    return Response({"detail": "Event capacity is full."}, status=status.HTTP_400_BAD_REQUEST)
                if existing:
                    existing.status = Registration.Status.REGISTERED
                    existing.registered_at = timezone.now()
                    existing.save(update_fields=["status", "registered_at"])
                    registration = existing
                else:
                    registration = Registration.objects.create(event=event, participant=request.user)
        except IntegrityError:
            return Response({"detail": "You are already registered for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(RegistrationSerializer(registration).data, status=status.HTTP_201_CREATED)


class RegistrationListView(generics.ListAPIView):
    serializer_class = RegistrationSerializer

    def get_queryset(self):
        return Registration.objects.filter(participant=self.request.user).select_related("event").order_by("-registered_at")

    def list(self, request, *args, **kwargs):
        denied = require_participant(request)
        return denied or super().list(request, *args, **kwargs)


class RegistrationCancelView(APIView):
    def delete(self, request, pk):
        denied = require_participant(request)
        if denied:
            return denied
        registration = get_object_or_404(Registration, pk=pk, participant=request.user)
        with transaction.atomic():
            Event.objects.select_for_update().get(pk=registration.event_id)
            registration.refresh_from_db()
            if registration.status == Registration.Status.CANCELLED:
                return Response({"detail": "Registration is already cancelled."}, status=status.HTTP_400_BAD_REQUEST)
            registration.status = Registration.Status.CANCELLED
            registration.save(update_fields=["status"])
        return Response(status=status.HTTP_204_NO_CONTENT)
