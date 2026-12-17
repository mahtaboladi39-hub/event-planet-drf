from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import Event, EventResult, Feedback, Registration, User


PASSWORD = "Pass-1234-Long!"


class FeedbackAndResultTests(APITestCase):
    def setUp(self):
        start = timezone.now() - timedelta(days=2)
        self.organizer = User.objects.create_user(
            "host@example.com", PASSWORD, name="Host", role=User.Role.ORGANIZER
        )
        self.other_organizer = User.objects.create_user(
            "other@example.com", PASSWORD, role=User.Role.ORGANIZER
        )
        self.first = User.objects.create_user("first@example.com", PASSWORD, name="First")
        self.second = User.objects.create_user("second@example.com", PASSWORD, name="Second")
        self.event = Event.objects.create(
            title="Workshop",
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=10,
            organizer=self.organizer,
            status=Event.Status.FINISHED,
        )
        self.feedback_url = reverse("event-feedback", args=[self.event.pk])
        self.results_url = reverse("event-results", args=[self.event.pk])
        self.publish_url = reverse("publish-results", args=[self.event.pk])

    def register(self, participant, status_value=Registration.Status.REGISTERED):
        return Registration.objects.create(
            event=self.event, participant=participant, status=status_value
        )

    def test_feedback_requires_finished_event_active_registration_and_rating_1_to_5(self):
        self.client.force_authenticate(self.first)
        no_registration = self.client.post(self.feedback_url, {"rating": 5}, format="json")
        self.register(self.first)
        valid = self.client.post(self.feedback_url, {"rating": 5, "comment": "Great"}, format="json")
        duplicate = self.client.post(self.feedback_url, {"rating": 4}, format="json")
        invalid_rating = self.client.post(self.feedback_url, {"rating": 6}, format="json")

        self.assertEqual(no_registration.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(valid.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(invalid_rating.status_code, status.HTTP_400_BAD_REQUEST)

        self.event.status = Event.Status.CLOSED
        self.event.save(update_fields=["status"])
        not_finished = self.client.post(self.feedback_url, {"rating": 3}, format="json")
        self.assertEqual(not_finished.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancelled_registration_cannot_submit_feedback(self):
        self.register(self.first, Registration.Status.CANCELLED)
        self.client.force_authenticate(self.first)

        response = self.client.post(self.feedback_url, {"rating": 5}, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_participants_read_only_their_feedback_and_organizer_reads_event_feedback(self):
        Feedback.objects.create(event=self.event, participant=self.first, rating=5)
        Feedback.objects.create(event=self.event, participant=self.second, rating=3)
        self.client.force_authenticate(self.first)

        own = self.client.get(self.feedback_url)
        self.assertEqual(own.status_code, status.HTTP_200_OK)
        self.assertEqual(len(own.data), 1)
        self.assertEqual(own.data[0]["participant"]["id"], self.first.pk)

        self.client.force_authenticate(self.organizer)
        all_feedback = self.client.get(self.feedback_url)
        self.assertEqual(all_feedback.status_code, status.HTTP_200_OK)
        self.assertEqual(len(all_feedback.data), 2)

        self.client.force_authenticate(self.other_organizer)
        self.assertEqual(self.client.get(reverse("organizer-feedback", args=[self.event.pk])).status_code,
                         status.HTTP_404_NOT_FOUND)

    def test_dual_role_user_can_read_own_feedback_for_another_organizers_event(self):
        dual = User.objects.create_user(
            "dual@example.com", PASSWORD, role=User.Role.PARTICIPANT, is_organizer=True
        )
        Feedback.objects.create(event=self.event, participant=dual, rating=4)
        self.client.force_authenticate(dual)

        response = self.client.get(self.feedback_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["participant"]["id"], dual.pk)

    def test_results_can_only_be_published_after_finish_for_registered_people(self):
        self.client.force_authenticate(self.organizer)
        self.event.status = Event.Status.PUBLISHED
        self.event.save(update_fields=["status"])
        early = self.client.post(self.publish_url, {"participant": self.first.pk, "rank": 1}, format="json")
        self.assertEqual(early.status_code, status.HTTP_400_BAD_REQUEST)

        self.event.status = Event.Status.FINISHED
        self.event.save(update_fields=["status"])
        not_registered = self.client.post(
            self.publish_url, {"participant": self.first.pk, "rank": 1}, format="json"
        )
        self.assertEqual(not_registered.status_code, status.HTTP_400_BAD_REQUEST)

        self.register(self.first)
        invalid_rank = self.client.post(
            self.publish_url, {"participant": self.first.pk, "rank": 0}, format="json"
        )
        published = self.client.post(
            self.publish_url,
            {"participant": self.first.pk, "rank": 1, "score": "9.50", "note": "Winner"},
            format="json",
        )
        updated = self.client.post(
            self.publish_url,
            {"participant": self.first.pk, "rank": 2, "score": "8.00", "note": "Updated"},
            format="json",
        )

        self.assertEqual(invalid_rank.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(published.status_code, status.HTTP_201_CREATED)
        self.assertEqual(updated.status_code, status.HTTP_201_CREATED)
        self.assertEqual(updated.data["id"], published.data["id"])
        self.assertEqual(EventResult.objects.filter(event=self.event, participant=self.first).count(), 1)
        self.assertEqual(updated.data["rank"], 2)

    def test_results_require_owner_and_are_public_only_after_event_finishes(self):
        result = EventResult.objects.create(event=self.event, participant=self.first, rank=1)
        self.client.force_authenticate(self.other_organizer)
        unauthorized = self.client.post(
            self.publish_url, {"participant": self.first.pk, "rank": 1}, format="json"
        )
        self.assertEqual(unauthorized.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(None)
        public_results = self.client.get(self.results_url)
        self.assertEqual(public_results.status_code, status.HTTP_200_OK)
        self.assertEqual(public_results.data["results"][0]["id"], result.pk)

        self.event.status = Event.Status.CLOSED
        self.event.save(update_fields=["status"])
        hidden_results = self.client.get(self.results_url)
        self.assertEqual(hidden_results.status_code, status.HTTP_404_NOT_FOUND)
