from django.contrib import admin
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token

from core.views import (
    AttributeListCreateView,
    EventAttributeDetailView,
    EventAttributeListCreateView,
    EventFeedbackView,
    EventParticipantsView,
    EventResultsView,
    EventStageDetailView,
    EventStageListCreateView,
    EventTransitionView,
    MeView,
    PublicEventDetailView,
    PublicEventListView,
    RegistrationCreateView,
    RegistrationListView,
    ResultPublishView,
    SignupView,
    OrganizerEventDetailView,
    OrganizerEventListCreateView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/register/", SignupView.as_view(), name="register"),
    path("api/v1/auth/login/", obtain_auth_token, name="login"),
    path("api/v1/auth/me/", MeView.as_view(), name="me"),
    path("api/v1/events/", PublicEventListView.as_view(), name="public-events"),
    path("api/v1/events/<int:pk>/", PublicEventDetailView.as_view(), name="public-event-detail"),
    path("api/v1/events/<int:event_id>/register/", RegistrationCreateView.as_view(), name="register-event"),
    path("api/v1/events/<int:event_id>/feedback/", EventFeedbackView.as_view(), name="event-feedback"),
    path("api/v1/events/<int:event_id>/results/", EventResultsView.as_view(), name="event-results"),
    path("api/v1/registrations/", RegistrationListView.as_view(), name="my-registrations"),
    path("api/v1/organizer/events/", OrganizerEventListCreateView.as_view(), name="organizer-events"),
    path("api/v1/organizer/events/<int:pk>/", OrganizerEventDetailView.as_view(), name="organizer-event-detail"),
    path("api/v1/organizer/events/<int:event_id>/transition/", EventTransitionView.as_view(), name="event-transition"),
    path("api/v1/organizer/events/<int:event_id>/stages/", EventStageListCreateView.as_view(), name="event-stages"),
    path("api/v1/organizer/events/<int:event_id>/stages/<int:pk>/", EventStageDetailView.as_view(), name="event-stage-detail"),
    path("api/v1/organizer/attributes/", AttributeListCreateView.as_view(), name="attributes"),
    path("api/v1/organizer/events/<int:event_id>/attributes/", EventAttributeListCreateView.as_view(), name="event-attributes"),
    path("api/v1/organizer/events/<int:event_id>/attributes/<int:pk>/", EventAttributeDetailView.as_view(), name="event-attribute-detail"),
    path("api/v1/organizer/events/<int:event_id>/participants/", EventParticipantsView.as_view(), name="event-participants"),
    path("api/v1/organizer/events/<int:event_id>/feedback/", EventFeedbackView.as_view(), name="organizer-feedback"),
    path("api/v1/organizer/events/<int:event_id>/results/", ResultPublishView.as_view(), name="publish-results"),
]
