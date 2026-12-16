from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Attribute, Event, EventAttributeValue, EventResult, Feedback, Registration, Stage, User
from .serializers import (
    AttributeSerializer,
    EventAttributeValueSerializer,
    EventResultSerializer,
    EventSerializer,
    FeedbackSerializer,
    RegistrationSerializer,
    SignupSerializer,
    StageSerializer,
    UserSerializer,
)


def require_role(request, role):
    if request.user.role != role:
        return Response({"detail": "You do not have permission to use this endpoint."}, status=status.HTTP_403_FORBIDDEN)
    return None


def owned_event(request, event_id):
    return get_object_or_404(Event, pk=event_id, organizer=request.user)


class SignupView(generics.CreateAPIView):
    serializer_class = SignupSerializer
    permission_classes = [AllowAny]


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class PublicEventListView(generics.ListAPIView):
    serializer_class = EventSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        events = Event.objects.filter(status=Event.Status.PUBLISHED).select_related("organizer")
        search = self.request.query_params.get("search")
        if search:
            events = events.filter(Q(title__icontains=search) | Q(description__icontains=search))
        return events.order_by("start_at", "pk")


class PublicEventDetailView(generics.RetrieveAPIView):
    serializer_class = EventSerializer
    permission_classes = [AllowAny]
    queryset = Event.objects.filter(status=Event.Status.PUBLISHED).select_related("organizer").prefetch_related("stages", "attribute_values__attribute")


class OrganizerEventListCreateView(generics.ListCreateAPIView):
    serializer_class = EventSerializer

    def get_queryset(self):
        return Event.objects.filter(organizer=self.request.user).select_related("organizer")

    def list(self, request, *args, **kwargs):
        denied = require_role(request, User.Role.ORGANIZER)
        return denied or super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        denied = require_role(request, User.Role.ORGANIZER)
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
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            self.permission_denied(request, message=denied.data["detail"])


class EventTransitionView(APIView):
    def post(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            return denied
        event = owned_event(request, event_id)
        try:
            event.transition_to(request.data.get("to"))
        except DjangoValidationError as exc:
            return Response({"detail": str(exc.message)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EventSerializer(event).data)


class EventStageListCreateView(APIView):
    def get(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            return denied
        event = owned_event(request, event_id)
        return Response(StageSerializer(event.stages.all(), many=True).data)

    def post(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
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
    def get_object(self, request, event_id, pk):
        event = owned_event(request, event_id)
        return get_object_or_404(Stage, event=event, pk=pk)

    def dispatch(self, request, *args, **kwargs):
        denied = require_role(request, User.Role.ORGANIZER) if request.user.is_authenticated else None
        if denied:
            return denied
        return super().dispatch(request, *args, **kwargs)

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
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            self.permission_denied(request, message=denied.data["detail"])


class EventAttributeListCreateView(APIView):
    def get(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            return denied
        event = owned_event(request, event_id)
        return Response(EventAttributeValueSerializer(event.attribute_values.select_related("attribute"), many=True).data)

    def post(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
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
        denied = require_role(request, User.Role.ORGANIZER) if request.user.is_authenticated else None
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


class RegistrationCreateView(APIView):
    def post(self, request, event_id):
        denied = require_role(request, User.Role.PARTICIPANT)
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
                active_count = Registration.objects.filter(event=event, status=Registration.Status.REGISTERED).count()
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
        denied = require_role(request, User.Role.PARTICIPANT)
        return denied or super().list(request, *args, **kwargs)


class RegistrationCancelView(APIView):
    def delete(self, request, pk):
        denied = require_role(request, User.Role.PARTICIPANT)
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


class EventParticipantsView(APIView):
    def get(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            return denied
        event = owned_event(request, event_id)
        registrations = Registration.objects.filter(event=event, status=Registration.Status.REGISTERED).select_related("participant")
        return Response([{"id": row.participant_id, "email": row.participant.email, "name": row.participant.name, "registered_at": row.registered_at} for row in registrations])


class EventFeedbackView(APIView):
    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        if request.user.role == User.Role.ORGANIZER:
            if event.organizer_id != request.user.id:
                return Response({"detail": "Event not found."}, status=status.HTTP_404_NOT_FOUND)
            feedback = event.feedback.select_related("participant")
        elif request.user.role == User.Role.PARTICIPANT:
            feedback = event.feedback.filter(participant=request.user)
        else:
            return Response({"detail": "You do not have permission to use this endpoint."}, status=status.HTTP_403_FORBIDDEN)
        return Response(FeedbackSerializer(feedback, many=True).data)

    def post(self, request, event_id):
        denied = require_role(request, User.Role.PARTICIPANT)
        if denied:
            return denied
        event = get_object_or_404(Event, pk=event_id)
        if event.status != Event.Status.FINISHED:
            return Response({"detail": "Feedback is available after the event is finished."}, status=status.HTTP_400_BAD_REQUEST)
        if not Registration.objects.filter(event=event, participant=request.user, status=Registration.Status.REGISTERED).exists():
            return Response({"detail": "You must be registered to leave feedback."}, status=status.HTTP_403_FORBIDDEN)
        serializer = FeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            feedback = serializer.save(event=event, participant=request.user)
        except IntegrityError:
            return Response({"detail": "You have already sent feedback for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(FeedbackSerializer(feedback).data, status=status.HTTP_201_CREATED)


class EventResultsView(generics.ListAPIView):
    serializer_class = EventResultSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        event = get_object_or_404(Event, pk=self.kwargs["event_id"], status=Event.Status.FINISHED)
        return event.results.select_related("participant").order_by("rank", "participant_id")


class ResultPublishView(APIView):
    def post(self, request, event_id):
        denied = require_role(request, User.Role.ORGANIZER)
        if denied:
            return denied
        event = owned_event(request, event_id)
        if event.status != Event.Status.FINISHED:
            return Response({"detail": "Results can be published only after the event is finished."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = EventResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participant = serializer.validated_data["participant"]
        if not Registration.objects.filter(event=event, participant=participant, status=Registration.Status.REGISTERED).exists():
            return Response({"detail": "Results can be added only for registered participants."}, status=status.HTTP_400_BAD_REQUEST)
        result, _ = EventResult.objects.update_or_create(
            event=event,
            participant=participant,
            defaults={key: value for key, value in serializer.validated_data.items() if key != "participant"},
        )
        return Response(EventResultSerializer(result).data, status=status.HTTP_201_CREATED)
