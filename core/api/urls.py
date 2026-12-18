from django.urls import path
from core.api.auth import MeView, RoleLoginView, SignupView
from core.api.events import (
    EventFeedbackView,
    EventResultsView,
    EventTransitionView,
    FinishedEventListView,
    HealthView,
    PublicEventDetailView,
    PublicEventListView,
    PublicEventReviewsView,
)
from core.api.organizer import (
    AttributeListCreateView,
    EventAttributeDetailView,
    EventAttributeListCreateView,
    EventParticipantsView,
    EventStageDetailView,
    EventStageListCreateView,
    OrganizerEventDetailView,
    OrganizerEventListCreateView,
    ResultPublishView,
)
from core.api.registrations import RegistrationCancelView, RegistrationCreateView, RegistrationListView


urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/register/", SignupView.as_view(), name="register"),
    path("auth/login/", RoleLoginView.as_view(), name="login"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("events/", PublicEventListView.as_view(), name="public-events"),
    path("events/finished/", FinishedEventListView.as_view(), name="finished-events"),
    path("events/<int:event_id>/reviews/", PublicEventReviewsView.as_view(), name="public-event-reviews"),
    path("events/<int:pk>/", PublicEventDetailView.as_view(), name="public-event-detail"),
    path("events/<int:event_id>/register/", RegistrationCreateView.as_view(), name="register-event"),
    path("events/<int:event_id>/feedback/", EventFeedbackView.as_view(), name="event-feedback"),
    path("events/<int:event_id>/results/", EventResultsView.as_view(), name="event-results"),
    path("registrations/", RegistrationListView.as_view(), name="my-registrations"),
    path("registrations/<int:pk>/", RegistrationCancelView.as_view(), name="cancel-registration"),
    path("organizer/events/", OrganizerEventListCreateView.as_view(), name="organizer-events"),
    path("organizer/events/<int:pk>/", OrganizerEventDetailView.as_view(), name="organizer-event-detail"),
    path("organizer/events/<int:event_id>/transition/", EventTransitionView.as_view(), name="event-transition"),
    path("organizer/events/<int:event_id>/stages/", EventStageListCreateView.as_view(), name="event-stages"),
    path("organizer/events/<int:event_id>/stages/<int:pk>/", EventStageDetailView.as_view(), name="event-stage-detail"),
    path("organizer/attributes/", AttributeListCreateView.as_view(), name="attributes"),
    path("organizer/events/<int:event_id>/attributes/", EventAttributeListCreateView.as_view(), name="event-attributes"),
    path("organizer/events/<int:event_id>/attributes/<int:pk>/", EventAttributeDetailView.as_view(), name="event-attribute-detail"),
    path("organizer/events/<int:event_id>/participants/", EventParticipantsView.as_view(), name="event-participants"),
    path("organizer/events/<int:event_id>/feedback/", EventFeedbackView.as_view(), name="organizer-feedback"),
    path("organizer/events/<int:event_id>/results/", ResultPublishView.as_view(), name="publish-results"),
]
