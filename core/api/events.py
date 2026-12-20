from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.common import IsOrganizer, IsParticipant, owned_event
from core.models import Event, Feedback, Registration, User
from core.serializers import EventResultSerializer, EventSerializer, FeedbackSerializer, PublicFeedbackSerializer


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class PublicEventListView(generics.ListAPIView):
    serializer_class = EventSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        events = Event.objects.filter(status=Event.Status.PUBLISHED).select_related("organizer")
        search = self.request.query_params.get("search")
        if search:
            events = events.filter(Q(title__icontains=search) | Q(description__icontains=search))
        category = self.request.query_params.get("category")
        if category and category in Event.Category.values:
            events = events.filter(category=category)
        return events.order_by("start_at", "pk")


class FinishedEventListView(generics.ListAPIView):
    serializer_class = EventSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Event.objects.filter(status=Event.Status.FINISHED).select_related("organizer").order_by("-end_at", "pk")


class PublicEventReviewsView(generics.ListAPIView):
    serializer_class = PublicFeedbackSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        event = get_object_or_404(Event, pk=self.kwargs["event_id"], status=Event.Status.FINISHED)
        return event.feedback.order_by("-created_at", "pk")


class PublicEventDetailView(generics.RetrieveAPIView):
    serializer_class = EventSerializer
    permission_classes = [AllowAny]
    queryset = Event.objects.filter(status=Event.Status.PUBLISHED).select_related("organizer").prefetch_related(
        "stages", "attribute_values__attribute"
    )


class EventTransitionView(APIView):
    permission_classes = [IsOrganizer]

    def post(self, request, event_id):
        with transaction.atomic():
            event = get_object_or_404(
                Event.objects.select_for_update(), pk=event_id, organizer=request.user
            )
            try:
                event.transition_to(request.data.get("to"))
            except DjangoValidationError as exc:
                return Response({"detail": str(exc.message)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EventSerializer(event).data)


class EventFeedbackView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsParticipant()]
        return [IsAuthenticated()]

    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        if request.user.can_organize_events and event.organizer_id == request.user.id:
            feedback = event.feedback.select_related("participant")
        elif request.user.role == User.Role.PARTICIPANT:
            feedback = event.feedback.filter(participant=request.user)
        elif request.user.can_organize_events:
            return Response({"detail": "Event not found."}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({"detail": "You do not have permission to use this endpoint."}, status=status.HTTP_403_FORBIDDEN)
        return Response(FeedbackSerializer(feedback, many=True).data)

    def post(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)
        if event.status != Event.Status.FINISHED:
            return Response({"detail": "Feedback is available after the event is finished."}, status=status.HTTP_400_BAD_REQUEST)
        is_registered = Registration.objects.filter(
            event=event,
            participant=request.user,
            status=Registration.Status.REGISTERED,
        ).exists()
        if not is_registered:
            return Response({"detail": "You must be registered to leave feedback."}, status=status.HTTP_403_FORBIDDEN)
        serializer = FeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                feedback = serializer.save(event=event, participant=request.user)
        except IntegrityError:
            return Response({"detail": "You have already sent feedback for this event."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(FeedbackSerializer(feedback).data, status=status.HTTP_201_CREATED)

    def _participant_feedback(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id, status=Event.Status.FINISHED)
        return event.feedback.filter(participant=request.user).first()

    def put(self, request, event_id):
        return self._update(request, event_id, partial=False)

    def patch(self, request, event_id):
        return self._update(request, event_id, partial=True)

    def _update(self, request, event_id, partial):
        feedback = self._participant_feedback(request, event_id)
        if not feedback:
            return Response({"detail": "Feedback not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = FeedbackSerializer(feedback, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(FeedbackSerializer(feedback).data)

    def delete(self, request, event_id):
        feedback = self._participant_feedback(request, event_id)
        if not feedback:
            return Response({"detail": "Feedback not found."}, status=status.HTTP_404_NOT_FOUND)
        feedback.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventResultsView(generics.ListAPIView):
    serializer_class = EventResultSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        event = get_object_or_404(Event, pk=self.kwargs["event_id"], status=Event.Status.FINISHED)
        return event.results.select_related("participant").order_by("rank", "participant_id")
