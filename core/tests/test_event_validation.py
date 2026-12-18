from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import Event, User


class EventValidationTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            "host@example.com", "Pass-1234-Long!", is_organizer=True
        )
        self.client.force_authenticate(self.organizer)
        self.start = timezone.now() + timedelta(days=5)
        self.end = self.start + timedelta(hours=4)

    def event_payload(self, **overrides):
        values = {
            "title": "Workshop",
            "description": "A test event",
            "start_at": self.start.isoformat(),
            "end_at": self.end.isoformat(),
            "capacity": 10,
        }
        values.update(overrides)
        return values

    def create_event(self, **overrides):
        values = {
            "title": "Workshop",
            "start_at": self.start,
            "end_at": self.end,
            "capacity": 10,
            "organizer": self.organizer,
        }
        values.update(overrides)
        return Event.objects.create(**values)

    def test_event_requires_valid_dates_and_positive_capacity(self):
        url = reverse("organizer-events")
        invalid_dates = self.client.post(
            url,
            self.event_payload(end_at=(self.start - timedelta(minutes=1)).isoformat()),
            format="json",
        )
        invalid_capacity = self.client.post(url, self.event_payload(capacity=0), format="json")

        self.assertEqual(invalid_dates.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(invalid_capacity.status_code, status.HTTP_400_BAD_REQUEST)

    def test_event_category_is_saved_and_public_events_can_be_filtered_by_it(self):
        created = self.client.post(
            reverse("organizer-events"),
            self.event_payload(category=Event.Category.SPORTS),
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["category"], Event.Category.SPORTS)

        event = Event.objects.get(pk=created.data["id"])
        event.transition_to(Event.Status.PUBLISHED)
        filtered = self.client.get(
            reverse("public-events"), {"category": Event.Category.SPORTS}
        )
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(filtered.data["results"][0]["category"], Event.Category.SPORTS)

    def test_event_status_is_read_only_and_only_valid_transitions_are_allowed(self):
        created = self.client.post(
            reverse("organizer-events"), self.event_payload(status="PUBLISHED"), format="json"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        event_id = created.data["id"]
        event_url = reverse("organizer-event-detail", args=[event_id])
        self.assertEqual(created.data["status"], Event.Status.DRAFT)

        direct_status = self.client.patch(event_url, {"status": "FINISHED"}, format="json")
        self.assertEqual(direct_status.status_code, status.HTTP_200_OK)
        self.assertEqual(direct_status.data["status"], Event.Status.DRAFT)

        transition_url = reverse("event-transition", args=[event_id])
        for target in ("CLOSED", "FINISHED", "DRAFT", "UNKNOWN"):
            response = self.client.post(transition_url, {"to": target}, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            self.client.post(transition_url, {"to": "PUBLISHED"}, format="json").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(transition_url, {"to": "PUBLISHED"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(transition_url, {"to": "CLOSED"}, format="json").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(transition_url, {"to": "FINISHED"}, format="json").status_code,
            status.HTTP_200_OK,
        )

    def test_published_event_times_cannot_be_changed(self):
        event = self.create_event(status=Event.Status.PUBLISHED)
        response = self.client.patch(
            reverse("organizer-event-detail", args=[event.pk]),
            {"start_at": (self.start + timedelta(hours=1)).isoformat()},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_partial_event_updates_preserve_dates_and_existing_stage_bounds(self):
        event = self.create_event()
        stage = self.client.post(
            reverse("event-stages", args=[event.pk]),
            {
                "order": 1,
                "title": "Opening",
                "start_at": self.start.isoformat(),
                "end_at": (self.start + timedelta(hours=1)).isoformat(),
            },
            format="json",
        )
        event_url = reverse("organizer-event-detail", args=[event.pk])
        invalid_end = self.client.patch(
            event_url,
            {"end_at": (self.start - timedelta(minutes=1)).isoformat()},
            format="json",
        )
        excludes_stage = self.client.patch(
            event_url,
            {"start_at": (self.start + timedelta(hours=1)).isoformat()},
            format="json",
        )

        self.assertEqual(stage.status_code, status.HTTP_201_CREATED)
        self.assertEqual(invalid_end.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(excludes_stage.status_code, status.HTTP_400_BAD_REQUEST)

    def test_stage_times_must_fit_event_and_order_is_unique_per_event(self):
        event = self.create_event()
        url = reverse("event-stages", args=[event.pk])
        stage = {
            "order": 1,
            "title": "Opening",
            "start_at": self.start.isoformat(),
            "end_at": (self.start + timedelta(hours=1)).isoformat(),
        }
        first = self.client.post(url, stage, format="json")
        duplicate = self.client.post(url, stage, format="json")
        outside = self.client.post(
            url,
            {
                **stage,
                "order": 2,
                "start_at": (self.start - timedelta(minutes=1)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(outside.status_code, status.HTTP_400_BAD_REQUEST)

    def test_stage_order_can_be_reused_for_another_event_and_event_is_url_scoped(self):
        first_event = self.create_event()
        second_event = self.create_event(title="Another workshop")
        payload = {
            "event": second_event.pk,
            "order": 1,
            "title": "Opening",
            "start_at": self.start.isoformat(),
            "end_at": (self.start + timedelta(hours=1)).isoformat(),
        }

        first_stage = self.client.post(reverse("event-stages", args=[first_event.pk]), payload, format="json")
        second_stage = self.client.post(reverse("event-stages", args=[second_event.pk]), payload, format="json")

        self.assertEqual(first_stage.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first_stage.data["event"], first_event.pk)
        self.assertEqual(second_stage.status_code, status.HTTP_201_CREATED)
