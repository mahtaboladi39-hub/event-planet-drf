from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.common import owned_event, require_organizer
from core.models import Attribute, Event, EventAttributeValue, EventResult, Registration, Stage
from core.serializers import (
    AttributeSerializer,
    EventAttributeValueSerializer,
    EventResultSerializer,
    EventSerializer,
    RegistrationSerializer,
    StageSerializer,
)


class OrganizerEventListCreateView(generics.ListCreateAPIView):
    serializer_class = EventSerializer

    def get_queryset(self):
        return Event.objects.filter(organizer=self.request.user).select_related("organizer")

    def list(self, request, *args, **kwargs):
        denied = require_organizer(request)
        return denied or super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        denied = require_organizer(request)
        if denied:
            return denied
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(organizer=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class OrganizerEventDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EventSerializer

    def get_queryset(self):
        return Event.objects.filter(organizer=self.request.user).select_related("organizer")

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        denied = require_organizer(request)
        if denied:
            self.permission_denied(request, message=denied.data["detail"])


class EventStageListCreateView(APIView):
    def get(self, request, event_id):
        denied = require_organizer(request)
        if denied:
            return denied
        event = owned_event(request, event_id)
        return Response(StageSerializer(event.stages.all(), many=True).data)

    def post(self, request, event_id):
        denied = require_organizer(request)
        if denied:
            return denied
        event = owned_event(request, event_id)
        serializer = StageSerializer(data=request.data, context={"event": event})
        serializer.is_valid(raise_exception=True)
        try:
            stage = serializer.save(event=event)
        except IntegrityError:
            return Response({"detail": "Stage order already exists for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(StageSerializer(stage).data, status=status.HTTP_201_CREATED)


class EventStageDetailView(APIView):
    def dispatch(self, request, *args, **kwargs):
        denied = require_organizer(request) if request.user.is_authenticated else None
        if denied:
            return denied
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, request, event_id, pk):
        event = owned_event(request, event_id)
        return get_object_or_404(Stage, event=event, pk=pk)

    def get(self, request, event_id, pk):
        return Response(StageSerializer(self.get_object(request, event_id, pk)).data)

    def patch(self, request, event_id, pk):
        stage = self.get_object(request, event_id, pk)
        serializer = StageSerializer(stage, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            return Response({"detail": "Stage order already exists for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.data)

    def put(self, request, event_id, pk):
        stage = self.get_object(request, event_id, pk)
        serializer = StageSerializer(stage, data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            return Response({"detail": "Stage order already exists for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.data)

    def delete(self, request, event_id, pk):
        self.get_object(request, event_id, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AttributeListCreateView(generics.ListCreateAPIView):
    queryset = Attribute.objects.all().order_by("name")
    serializer_class = AttributeSerializer

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        denied = require_organizer(request)
        if denied:
            self.permission_denied(request, message=denied.data["detail"])


class EventAttributeListCreateView(APIView):
    def get(self, request, event_id):
        denied = require_organizer(request)
        if denied:
            return denied
        event = owned_event(request, event_id)
        values = event.attribute_values.select_related("attribute")
        return Response(EventAttributeValueSerializer(values, many=True).data)

    def post(self, request, event_id):
        denied = require_organizer(request)
        if denied:
            return denied
        event = owned_event(request, event_id)
        serializer = EventAttributeValueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = serializer.save(event=event)
        except (IntegrityError, DjangoValidationError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EventAttributeValueSerializer(item).data, status=status.HTTP_201_CREATED)


class EventAttributeDetailView(APIView):
    def dispatch(self, request, *args, **kwargs):
        denied = require_organizer(request) if request.user.is_authenticated else None
        if denied:
            return denied
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, request, event_id, pk):
        event = owned_event(request, event_id)
        return get_object_or_404(EventAttributeValue, event=event, pk=pk)

    def get(self, request, event_id, pk):
        return Response(EventAttributeValueSerializer(self.get_object(request, event_id, pk)).data)

    def patch(self, request, event_id, pk):
        item = self.get_object(request, event_id, pk)
        serializer = EventAttributeValueSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            item = serializer.save()
        except (IntegrityError, DjangoValidationError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EventAttributeValueSerializer(item).data)

    def put(self, request, event_id, pk):
        item = self.get_object(request, event_id, pk)
        serializer = EventAttributeValueSerializer(item, data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save()
        return Response(EventAttributeValueSerializer(item).data)

    def delete(self, request, event_id, pk):
        self.get_object(request, event_id, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventParticipantsView(APIView):
    def get(self, request, event_id):
        denied = require_organizer(request)
        if denied:
            return denied
        event = owned_event(request, event_id)
        registrations = Registration.objects.filter(
            event=event,
            status=Registration.Status.REGISTERED,
        ).select_related("participant")
        data = [
            {
                "id": row.participant_id,
                "email": row.participant.email,
                "name": row.participant.name,
                "registered_at": row.registered_at,
            }
            for row in registrations
        ]
        return Response(data)


class ResultPublishView(APIView):
    def post(self, request, event_id):
        denied = require_organizer(request)
        if denied:
            return denied
        event = owned_event(request, event_id)
        if event.status != Event.Status.FINISHED:
            return Response({"detail": "Results can be published only after the event is finished."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = EventResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participant = serializer.validated_data["participant"]
        is_registered = Registration.objects.filter(
            event=event,
            participant=participant,
            status=Registration.Status.REGISTERED,
        ).exists()
        if not is_registered:
            return Response({"detail": "Results can be added only for registered participants."}, status=status.HTTP_400_BAD_REQUEST)
        result, _ = EventResult.objects.update_or_create(
            event=event,
            participant=participant,
            defaults={key: value for key, value in serializer.validated_data.items() if key != "participant"},
        )
        return Response(EventResultSerializer(result).data, status=status.HTTP_201_CREATED)
