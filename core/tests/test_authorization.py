from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import Attribute, Event, EventAttributeValue, Stage, User


class AuthorizationTests(APITestCase):
    def setUp(self):
        start = timezone.now() + timedelta(days=5)
        self.owner = User.objects.create_user(
            "owner@example.com", "Pass-1234-Long!", role=User.Role.ORGANIZER
        )
        self.other = User.objects.create_user(
            "other@example.com", "Pass-1234-Long!", role=User.Role.ORGANIZER
        )
        self.participant = User.objects.create_user("member@example.com", "Pass-1234-Long!")
        self.event = Event.objects.create(
            title="Owned event",
            start_at=start,
            end_at=start + timedelta(hours=3),
            capacity=12,
            organizer=self.owner,
        )
        self.stage = Stage.objects.create(
            event=self.event,
            order=1,
            title="Opening",
            start_at=start,
            end_at=start + timedelta(hours=1),
        )
        self.attribute = Attribute.objects.create(
            name="Difficulty", slug="difficulty", value_type=Attribute.ValueType.STRING
        )
        self.attribute_value = EventAttributeValue.objects.create(
            event=self.event, attribute=self.attribute, value_str="beginner"
        )

    def test_stage_and_attribute_detail_require_authentication(self):
        stage_url = reverse("event-stage-detail", args=[self.event.pk, self.stage.pk])
        attribute_url = reverse("event-attribute-detail", args=[self.event.pk, self.attribute_value.pk])

        self.assertEqual(self.client.get(stage_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(attribute_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_all_protected_route_methods_return_standard_401_without_token(self):
        requests = [
            ("GET", reverse("me")),
            ("POST", reverse("register-event", args=[999])),
            ("GET", reverse("event-feedback", args=[999])),
            ("POST", reverse("event-feedback", args=[999])),
            ("GET", reverse("my-registrations")),
            ("DELETE", reverse("cancel-registration", args=[999])),
            ("GET", reverse("organizer-events")),
            ("POST", reverse("organizer-events")),
            ("GET", reverse("organizer-event-detail", args=[999])),
            ("PATCH", reverse("organizer-event-detail", args=[999])),
            ("DELETE", reverse("organizer-event-detail", args=[999])),
            ("POST", reverse("event-transition", args=[999])),
            ("GET", reverse("event-stages", args=[999])),
            ("POST", reverse("event-stages", args=[999])),
            ("GET", reverse("event-stage-detail", args=[999, 999])),
            ("PATCH", reverse("event-stage-detail", args=[999, 999])),
            ("PUT", reverse("event-stage-detail", args=[999, 999])),
            ("DELETE", reverse("event-stage-detail", args=[999, 999])),
            ("GET", reverse("attributes")),
            ("POST", reverse("attributes")),
            ("GET", reverse("event-attributes", args=[999])),
            ("POST", reverse("event-attributes", args=[999])),
            ("GET", reverse("event-attribute-detail", args=[999, 999])),
            ("PATCH", reverse("event-attribute-detail", args=[999, 999])),
            ("PUT", reverse("event-attribute-detail", args=[999, 999])),
            ("DELETE", reverse("event-attribute-detail", args=[999, 999])),
            ("GET", reverse("event-participants", args=[999])),
            ("GET", reverse("organizer-feedback", args=[999])),
            ("POST", reverse("publish-results", args=[999])),
        ]

        for method, url in requests:
            with self.subTest(method=method, url=url):
                response = self.client.generic(method, url, data="{}", content_type="application/json")
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_participant_is_forbidden_from_stage_and_attribute_detail(self):
        self.client.force_authenticate(self.participant)
        stage_url = reverse("event-stage-detail", args=[self.event.pk, self.stage.pk])
        attribute_url = reverse("event-attribute-detail", args=[self.event.pk, self.attribute_value.pk])

        self.assertEqual(self.client.get(stage_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(attribute_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_other_organizer_cannot_read_an_event_or_its_nested_resources(self):
        self.client.force_authenticate(self.other)
        urls = [
            reverse("organizer-event-detail", args=[self.event.pk]),
            reverse("event-stages", args=[self.event.pk]),
            reverse("event-stage-detail", args=[self.event.pk, self.stage.pk]),
            reverse("event-attributes", args=[self.event.pk]),
            reverse("event-attribute-detail", args=[self.event.pk, self.attribute_value.pk]),
            reverse("event-participants", args=[self.event.pk]),
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_other_organizer_cannot_edit_delete_or_transition_an_event(self):
        self.client.force_authenticate(self.other)
        event_url = reverse("organizer-event-detail", args=[self.event.pk])
        stage_url = reverse("event-stage-detail", args=[self.event.pk, self.stage.pk])
        attribute_url = reverse("event-attribute-detail", args=[self.event.pk, self.attribute_value.pk])

        responses = [
            self.client.patch(event_url, {"title": "Stolen"}, format="json"),
            self.client.delete(event_url),
            self.client.delete(stage_url),
            self.client.patch(attribute_url, {"value": "stolen"}, format="json"),
            self.client.post(reverse("event-transition", args=[self.event.pk]), {"to": "PUBLISHED"}, format="json"),
            self.client.post(reverse("publish-results", args=[self.event.pk]), {}, format="json"),
        ]

        self.assertTrue(all(response.status_code == status.HTTP_404_NOT_FOUND for response in responses))
        self.event.refresh_from_db()
        self.assertEqual(self.event.title, "Owned event")
        self.assertEqual(self.event.status, Event.Status.DRAFT)
