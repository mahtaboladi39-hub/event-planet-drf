from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.common import IsParticipant
from core.models import Event, Registration
from core.serializers import RegistrationSerializer


class RegistrationCreateView(APIView):
    permission_classes = [IsParticipant]

    def post(self, request, event_id):
        try:
            with transaction.atomic():
                event = get_object_or_404(Event.objects.select_for_update(), pk=event_id)
                if event.status != Event.Status.PUBLISHED:
                    return Response({"detail": "Only published events accept registrations."}, status=status.HTTP_400_BAD_REQUEST)
                scope = request.data.get("scope", Registration.Scope.EVENT)
                if scope not in Registration.Scope.values:
                    return Response({"detail": "scope must be EVENT or FIRST_STAGE."}, status=status.HTTP_400_BAD_REQUEST)
                if scope == Registration.Scope.FIRST_STAGE and not event.stages.exists():
                    return Response({"detail": "This event has no stages."}, status=status.HTTP_400_BAD_REQUEST)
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
                    existing.scope = scope
                    existing.registered_at = timezone.now()
                    existing.save(update_fields=["status", "scope", "registered_at"])
                    registration = existing
                else:
                    registration = Registration.objects.create(event=event, participant=request.user, scope=scope)
        except IntegrityError:
            return Response({"detail": "You are already registered for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(RegistrationSerializer(registration).data, status=status.HTTP_201_CREATED)


class RegistrationListView(generics.ListAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [IsParticipant]

    def get_queryset(self):
        return Registration.objects.filter(participant=self.request.user).select_related("event").order_by("-registered_at")


class RegistrationCancelView(APIView):
    permission_classes = [IsParticipant]

    def delete(self, request, pk):
        registration = get_object_or_404(Registration, pk=pk, participant=request.user)
        with transaction.atomic():
            Event.objects.select_for_update().get(pk=registration.event_id)
            registration.refresh_from_db()
            if registration.status == Registration.Status.CANCELLED:
                return Response({"detail": "Registration is already cancelled."}, status=status.HTTP_400_BAD_REQUEST)
            registration.status = Registration.Status.CANCELLED
            registration.save(update_fields=["status"])
        return Response(status=status.HTTP_204_NO_CONTENT)
