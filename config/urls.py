from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("", TemplateView.as_view(template_name="core/index.html"), name="home"),
    path("account/", TemplateView.as_view(template_name="core/account.html"), name="account"),
    path("organizer/", TemplateView.as_view(template_name="core/organizer.html"), name="organizer-account"),
    path("api-docs/", TemplateView.as_view(template_name="core/api_docs.html"), name="api-docs"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("core.api.urls")),
]
