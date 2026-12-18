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

    def test_public_signup_cannot_set_organizer_privilege_flags(self):
        response = self.client.post(
            reverse("register"),
            {
                "email": "attacker@example.com",
                "name": "Attacker",
                "password": PASSWORD,
                "is_organizer": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email__iexact="attacker@example.com").exists())

    def test_same_email_can_create_and_log_into_separate_role_accounts(self):
        email = "Member@Example.com"
        participant_password = "Participant-Password-123!"
        organizer_password = "Organizer-Password-456!"
        participant_signup = self.client.post(
            reverse("register"),
            {"email": email, "name": "Member", "password": participant_password, "role": "PARTICIPANT"},
            format="json",
        )
        organizer_signup = self.client.post(
            reverse("register"),
            {"email": email.lower(), "name": "Host", "password": organizer_password, "role": "ORGANIZER"},
            format="json",
        )

        self.assertEqual(participant_signup.status_code, status.HTTP_201_CREATED)
        self.assertEqual(organizer_signup.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(participant_signup.data["id"], organizer_signup.data["id"])
        self.assertEqual(participant_signup.data["email"], organizer_signup.data["email"])
        self.assertEqual(participant_signup.data["role"], User.Role.PARTICIPANT)
        self.assertEqual(organizer_signup.data["role"], User.Role.ORGANIZER)

        duplicate = self.client.post(
            reverse("register"),
            {"email": email.upper(), "name": "Another host", "password": organizer_password, "role": "ORGANIZER"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        ambiguous_login = self.client.post(
            reverse("login"), {"email": email, "password": participant_password}, format="json"
        )
        self.assertEqual(ambiguous_login.status_code, status.HTTP_400_BAD_REQUEST)

        participant_login = self.client.post(
            reverse("login"),
            {"email": email, "password": participant_password, "role": "PARTICIPANT"},
            format="json",
        )
        organizer_login = self.client.post(
            reverse("login"),
            {"email": email, "password": organizer_password, "role": "ORGANIZER"},
            format="json",
        )
        self.assertEqual(participant_login.status_code, status.HTTP_200_OK)
        self.assertEqual(organizer_login.status_code, status.HTTP_200_OK)
        self.assertNotEqual(participant_login.data["token"], organizer_login.data["token"])

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {participant_login.data['token']}")
        self.assertEqual(self.client.get(reverse("me")).data["role"], User.Role.PARTICIPANT)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {organizer_login.data['token']}")
        self.assertEqual(self.client.get(reverse("me")).data["role"], User.Role.ORGANIZER)
        self.assertEqual(self.client.get(reverse("organizer-events")).status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {participant_login.data['token']}")
        self.assertEqual(self.client.get(reverse("organizer-events")).status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_authentication_selects_the_staff_account_with_a_shared_email(self):
        from django.contrib.auth import authenticate

        email = "shared-admin@example.com"
        participant = User.objects.create_user(email, PASSWORD)
        organizer = User.objects.create_user(
            email, PASSWORD + "Host", role=User.Role.ORGANIZER, is_staff=True
        )

        self.assertNotEqual(participant.pk, organizer.pk)
        self.assertEqual(authenticate(username=email, password=PASSWORD + "Host"), organizer)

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

    def test_superuser_can_use_an_email_already_owned_by_a_participant(self):
        participant = User.objects.create_user("shared@example.com", PASSWORD)
        admin = User.objects.create_superuser("shared@example.com", PASSWORD + "Admin")

        self.assertNotEqual(participant.pk, admin.pk)
        self.assertEqual(admin.role, User.Role.ORGANIZER)
        self.assertTrue(admin.is_superuser)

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
