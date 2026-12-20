import threading
from datetime import timedelta
from unittest import skipUnless

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase, APIClient

from core.models import Event, Registration, Stage, User


PASSWORD = "Pass-1234-Long!"


class RegistrationTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            "host@example.com", PASSWORD, role=User.Role.ORGANIZER
        )
        self.first = User.objects.create_user("first@example.com", PASSWORD)
        self.second = User.objects.create_user("second@example.com", PASSWORD)
        start = timezone.now() + timedelta(days=5)
        self.event = Event.objects.create(
            title="Limited workshop",
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=1,
            organizer=self.organizer,
            status=Event.Status.PUBLISHED,
        )
        self.url = reverse("register-event", args=[self.event.pk])

    def test_only_published_events_accept_participant_registrations(self):
        self.client.force_authenticate(self.first)
        self.event.status = Event.Status.DRAFT
        self.event.save(update_fields=["status"])
        self.assertEqual(self.client.post(self.url).status_code, status.HTTP_400_BAD_REQUEST)
        self.event.status = Event.Status.CLOSED
        self.event.save(update_fields=["status"])
        self.assertEqual(self.client.post(self.url).status_code, status.HTTP_400_BAD_REQUEST)

    def test_capacity_and_duplicate_active_registration_are_enforced(self):
        self.client.force_authenticate(self.first)
        first = self.client.post(self.url)
        duplicate = self.client.post(self.url)
        self.client.force_authenticate(self.second)
        full = self.client.post(self.url)

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(full.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            Registration.objects.filter(event=self.event, status=Registration.Status.REGISTERED).count(),
            1,
        )

    def test_participants_only_list_and_cancel_their_own_registrations(self):
        registration = Registration.objects.create(event=self.event, participant=self.first)
        self.client.force_authenticate(self.second)

        listing = self.client.get(reverse("my-registrations"))
        forbidden_cancel = self.client.delete(reverse("cancel-registration", args=[registration.pk]))

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 0)
        self.assertEqual(forbidden_cancel.status_code, status.HTTP_404_NOT_FOUND)

    def test_cancel_frees_capacity_and_reactivation_refreshes_registration_time(self):
        self.client.force_authenticate(self.first)
        initial = self.client.post(self.url)
        registration = Registration.objects.get(pk=initial.data["id"])
        old_time = timezone.now() - timedelta(days=1)
        Registration.objects.filter(pk=registration.pk).update(registered_at=old_time)

        cancel = self.client.delete(reverse("cancel-registration", args=[registration.pk]))
        reactivated = self.client.post(self.url)
        registration.refresh_from_db()

        self.assertEqual(cancel.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(reactivated.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reactivated.data["id"], registration.pk)
        self.assertEqual(registration.status, Registration.Status.REGISTERED)
        self.assertGreater(registration.registered_at, old_time)

    def test_organizer_cannot_register_and_dual_role_participant_can(self):
        self.client.force_authenticate(self.organizer)
        self.assertEqual(self.client.post(self.url).status_code, status.HTTP_403_FORBIDDEN)
        self.organizer.is_organizer = True
        self.organizer.role = User.Role.PARTICIPANT
        self.organizer.save(update_fields=["is_organizer", "role"])
        self.assertEqual(self.client.post(self.url).status_code, status.HTTP_201_CREATED)

    def test_capacity_cannot_be_lowered_below_active_registrations(self):
        self.event.capacity = 2
        self.event.save(update_fields=["capacity"])
        Registration.objects.create(event=self.event, participant=self.first)
        Registration.objects.create(event=self.event, participant=self.second)
        self.client.force_authenticate(self.organizer)

        response = self.client.patch(
            reverse("organizer-event-detail", args=[self.event.pk]), {"capacity": 1}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancellation_remains_allowed_after_event_finishes(self):
        registration = Registration.objects.create(event=self.event, participant=self.first)
        self.event.status = Event.Status.FINISHED
        self.event.save(update_fields=["status"])
        self.client.force_authenticate(self.first)

        response = self.client.delete(reverse("cancel-registration", args=[registration.pk]))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_participant_can_register_for_multiple_stages_and_each_stage_has_its_own_capacity(self):
        self.event.capacity = 1
        self.event.save(update_fields=["capacity"])
        first_stage = Stage.objects.create(
            event=self.event, order=1, title="First", start_at=self.event.start_at,
            end_at=self.event.start_at + timedelta(minutes=45), capacity=1,
        )
        second_stage = Stage.objects.create(
            event=self.event, order=2, title="Second", start_at=self.event.start_at + timedelta(minutes=45),
            end_at=self.event.end_at, capacity=1,
        )
        self.client.force_authenticate(self.first)
        first = self.client.post(self.url, {"scope": "STAGE", "stage": first_stage.pk}, format="json")
        second = self.client.post(self.url, {"scope": "STAGE", "stage": second_stage.pk}, format="json")
        duplicate = self.client.post(self.url, {"scope": "STAGE", "stage": first_stage.pk}, format="json")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Registration.objects.filter(event=self.event, participant=self.first).count(), 2)

    def test_event_and_stage_registration_cannot_coexist_for_one_participant(self):
        first_stage = Stage.objects.create(
            event=self.event, order=1, title="First", start_at=self.event.start_at,
            end_at=self.event.start_at + timedelta(minutes=45), capacity=2,
        )
        self.client.force_authenticate(self.first)
        stage_registration = self.client.post(
            self.url, {"scope": "STAGE", "stage": first_stage.pk}, format="json"
        )
        event_after_stage = self.client.post(self.url, {"scope": "EVENT"}, format="json")

        self.client.force_authenticate(self.second)
        event_registration = self.client.post(self.url, {"scope": "EVENT"}, format="json")
        stage_after_event = self.client.post(
            self.url, {"scope": "STAGE", "stage": first_stage.pk}, format="json"
        )

        self.assertEqual(stage_registration.status_code, status.HTTP_201_CREATED)
        self.assertEqual(event_after_stage.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(event_registration.status_code, status.HTTP_201_CREATED)
        self.assertEqual(stage_after_event.status_code, status.HTTP_400_BAD_REQUEST)


@skipUnless(connection.features.has_select_for_update, "Database has no row-level SELECT FOR UPDATE")
class RegistrationConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def test_two_participants_cannot_overbook_one_remaining_place(self):
        organizer = User.objects.create_user("host@example.com", PASSWORD, role=User.Role.ORGANIZER)
        participants = [
            User.objects.create_user(f"member{number}@example.com", PASSWORD)
            for number in range(2)
        ]
        start = timezone.now() + timedelta(days=5)
        event = Event.objects.create(
            title="Concurrent workshop",
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=1,
            organizer=organizer,
            status=Event.Status.PUBLISHED,
        )
        url = reverse("register-event", args=[event.pk])
        barrier = threading.Barrier(2)
        results = []

        def register(user_id):
            close_old_connections()
            try:
                user = User.objects.get(pk=user_id)
                client = APIClient()
                client.force_authenticate(user)
                barrier.wait(timeout=10)
                results.append(client.post(url).status_code)
            finally:
                close_old_connections()

        threads = [threading.Thread(target=register, args=(user.pk,)) for user in participants]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertCountEqual(results, [status.HTTP_201_CREATED, status.HTTP_400_BAD_REQUEST])
