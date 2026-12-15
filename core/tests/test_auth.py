from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import Event, EventResult, User


PASSWORD = "S3cure-EventPlanet-Password!"


class AuthenticationTests(APITestCase):
    def test_public_signup_creates_participant_and_never_returns_password(self):
        response = self.client.post(
            reverse("register"),
            {"email": "member@example.com", "name": "Member", "password": PASSWORD},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="member@example.com")
        self.assertEqual(user.role, User.Role.PARTICIPANT)
        self.assertFalse(user.is_organizer)
        self.assertNotIn("password", response.data)

    def test_public_signup_rejects_role_assignment(self):
        response = self.client.post(
            reverse("register"),
            {"email": "attacker@example.com", "name": "Attacker", "password": PASSWORD, "role": "ORGANIZER"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="attacker@example.com").exists())

    def test_login_and_me_only_return_authenticated_users_own_data(self):
        user = User.objects.create_user("member@example.com", PASSWORD, name="Member")
        login = self.client.post(
            reverse("login"), {"username": user.email, "password": PASSWORD}, format="json"
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertTrue(login.data["token"])

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {login.data['token']}")
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], user.email)
        self.assertNotIn("password", response.data)

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            reverse("login"), {"username": "missing@example.com", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_protected_routes_return_401_without_token(self):
        for url in (reverse("me"), reverse("organizer-events"), reverse("my-registrations")):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_superuser_manager_provisions_an_organizer(self):
        admin = User.objects.create_superuser("admin@example.com", PASSWORD)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.can_organize_events)

    def test_participant_is_forbidden_from_organizer_routes(self):
        participant = User.objects.create_user("member@example.com", PASSWORD)
        self.client.force_authenticate(participant)

        response = self.client.get(reverse("organizer-events"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_one_account_can_keep_participant_access_and_get_organizer_access(self):
        user = User.objects.create_user(
            "dual@example.com", PASSWORD, role=User.Role.PARTICIPANT, is_organizer=True
        )
        self.client.force_authenticate(user)

        response = self.client.get(reverse("organizer-events"))

        self.assertEqual(user.role, User.Role.PARTICIPANT)
        self.assertTrue(user.can_organize_events)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_public_events_do_not_expose_organizer_email_or_roles(self):
        organizer = User.objects.create_user(
            "host@example.com", PASSWORD, name="Host", role=User.Role.ORGANIZER
        )
        start = timezone.now() + timedelta(days=3)
        event = Event.objects.create(
            title="Public workshop",
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=20,
            organizer=organizer,
            status=Event.Status.PUBLISHED,
        )

        detail = self.client.get(reverse("public-event-detail", args=[event.pk]))
        listing = self.client.get(reverse("public-events"))

        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["organizer"], {"id": organizer.pk, "name": "Host"})
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        public_event = listing.data["results"][0]
        self.assertEqual(public_event["organizer"], {"id": organizer.pk, "name": "Host"})

    def test_feedback_participant_representation_does_not_expose_email(self):
        from core.models import Feedback

        organizer = User.objects.create_user(
            "host@example.com", PASSWORD, name="Host", role=User.Role.ORGANIZER
        )
        participant = User.objects.create_user("member@example.com", PASSWORD, name="Member")
        start = timezone.now() - timedelta(days=2)
        event = Event.objects.create(
            title="Finished workshop",
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=20,
            organizer=organizer,
            status=Event.Status.FINISHED,
        )
        Feedback.objects.create(event=event, participant=participant, rating=5)

        self.client.force_authenticate(organizer)
        response = self.client.get(reverse("event-feedback", args=[event.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["participant"], {"id": participant.pk, "name": "Member"})

    def test_public_results_do_not_expose_participant_email_or_role(self):
        organizer = User.objects.create_user(
            "host@example.com", PASSWORD, name="Host", role=User.Role.ORGANIZER
        )
        participant = User.objects.create_user("member@example.com", PASSWORD, name="Member")
        start = timezone.now() - timedelta(days=2)
        event = Event.objects.create(
            title="Finished workshop",
            start_at=start,
            end_at=start + timedelta(hours=2),
            capacity=20,
            organizer=organizer,
            status=Event.Status.FINISHED,
        )
        EventResult.objects.create(event=event, participant=participant, rank=1)

        response = self.client.get(reverse("event-results", args=[event.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        result = response.data["results"][0]
        self.assertEqual(result["participant"], participant.pk)
        self.assertEqual(result["participant_name"], "Member")
        self.assertNotIn("email", result)
