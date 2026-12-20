from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import Attribute, Event, EventAttributeValue, User


class DynamicAttributeTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            "host@example.com", "Pass-1234-Long!", is_organizer=True
        )
        self.client.force_authenticate(self.organizer)
        start = timezone.now() + timedelta(days=5)
        self.events = [
            Event.objects.create(
                title=f"Event {number}",
                start_at=start,
                end_at=start + timedelta(hours=2),
                capacity=20,
                organizer=self.organizer,
            )
            for number in (1, 2)
        ]

    def add_value(self, event, attribute, value):
        return self.client.post(
            reverse("event-attributes", args=[event.pk]),
            {"attribute": attribute.pk, "value": value},
            format="json",
        )

    def test_all_supported_types_store_in_the_matching_column_including_false_and_zero(self):
        cases = [
            ("Topic", Attribute.ValueType.STRING, "", "value_str", ""),
            ("Round count", Attribute.ValueType.INTEGER, 0, "value_int", 0),
            ("Required", Attribute.ValueType.BOOLEAN, False, "value_bool", False),
            ("Event date", Attribute.ValueType.DATE, "2026-12-31", "value_date", "2026-12-31"),
        ]
        for name, value_type, value, column, expected in cases:
            with self.subTest(value_type=value_type):
                attribute = Attribute.objects.create(
                    name=name, slug=name.lower().replace(" ", "-"), value_type=value_type
                )
                response = self.add_value(self.events[0], attribute, value)
                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
                stored = EventAttributeValue.objects.get(pk=response.data["id"])
                stored_expected = date.fromisoformat(expected) if column == "value_date" else expected
                self.assertEqual(getattr(stored, column), stored_expected)
                self.assertEqual(response.json()["value"], expected)

    def test_wrong_types_boolean_as_integer_and_null_are_rejected(self):
        integer = Attribute.objects.create(
            name="Rounds", slug="rounds", value_type=Attribute.ValueType.INTEGER
        )
        boolean = Attribute.objects.create(
            name="Required", slug="required", value_type=Attribute.ValueType.BOOLEAN
        )

        for attribute, value in ((integer, True), (integer, "3"), (boolean, 1), (boolean, None)):
            with self.subTest(attribute=attribute.name, value=value):
                response = self.add_value(self.events[0], attribute, value)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_attribute_definition_can_be_reused_but_event_value_is_unique(self):
        attribute = Attribute.objects.create(
            name="Platform", slug="platform-test", value_type=Attribute.ValueType.STRING
        )

        first = self.add_value(self.events[0], attribute, "online")
        second = self.add_value(self.events[1], attribute, "in person")
        duplicate = self.add_value(self.events[0], attribute, "hybrid")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

    def test_used_attribute_type_cannot_change(self):
        attribute = Attribute.objects.create(
            name="Experience", slug="experience", value_type=Attribute.ValueType.STRING
        )
        EventAttributeValue.objects.create(
            event=self.events[0], attribute=attribute, value_str="beginner"
        )
        attribute.value_type = Attribute.ValueType.INTEGER

        with self.assertRaises(ValidationError):
            attribute.full_clean()

    def test_attribute_values_are_only_managed_for_owned_events(self):
        other = User.objects.create_user(
            "other@example.com", "Pass-1234-Long!", is_organizer=True
        )
        attribute = Attribute.objects.create(
            name="Format", slug="format", value_type=Attribute.ValueType.STRING
        )
        value = EventAttributeValue.objects.create(
            event=self.events[0], attribute=attribute, value_str="online"
        )
        self.client.force_authenticate(other)

        response = self.client.patch(
            reverse("event-attribute-detail", args=[self.events[0].pk, value.pk]),
            {"value": "stolen"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_put_duplicate_attribute_value_returns_bad_request(self):
        first_attribute = Attribute.objects.create(
            name="First format", slug="first-format", value_type=Attribute.ValueType.STRING
        )
        second_attribute = Attribute.objects.create(
            name="Second format", slug="second-format", value_type=Attribute.ValueType.STRING
        )
        original = self.add_value(self.events[0], first_attribute, "online")
        self.add_value(self.events[0], second_attribute, "in person")

        response = self.client.put(
            reverse("event-attribute-detail", args=[self.events[0].pk, original.data["id"]]),
            {"attribute": second_attribute.pk, "value": "hybrid"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(EventAttributeValue.objects.get(pk=original.data["id"]).value_str, "online")
