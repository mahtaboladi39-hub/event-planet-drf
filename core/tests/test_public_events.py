from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import Event, User


class PublicEventTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            "host@example.com", "Pass-1234-Long!", role=User.Role.ORGANIZER
        )
        self.start = timezone.now() + timedelta(days=10)

    def make_event(self, title, event_status, day_offset=0):
        start = self.start + timedelta(days=day_offset)
        return Event.objects.create(
            title=title,
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=10,
            organizer=self.organizer,
            status=event_status,
        )

    def test_health_endpoint_is_public_and_reports_ok(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "ok"})

    def test_only_published_events_are_listed_or_publicly_retrievable(self):
        published = self.make_event("Published", Event.Status.PUBLISHED)
        hidden = [
            self.make_event("Draft", Event.Status.DRAFT, 1),
            self.make_event("Closed", Event.Status.CLOSED, 2),
            self.make_event("Finished", Event.Status.FINISHED, 3),
        ]

        listing = self.client.get(reverse("public-events"))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in listing.data["results"]], [published.pk])
        for event in hidden:
            with self.subTest(status=event.status):
                detail = self.client.get(reverse("public-event-detail", args=[event.pk]))
                self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_public_event_list_uses_twenty_item_pages(self):
        for number in range(21):
            self.make_event(f"Published {number:02d}", Event.Status.PUBLISHED, number)

        response = self.client.get(reverse("public-events"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 21)
        self.assertEqual(len(response.data["results"]), 20)
        self.assertIsNotNone(response.data["next"])
