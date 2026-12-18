from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model


class EmailRoleBackend(ModelBackend):
    """Keep Django admin authentication unambiguous when role accounts share an email."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = kwargs.get("email") or username
        if email is None or password is None:
            return None

        User = get_user_model()
        candidates = User._default_manager.filter(email__iexact=email)
        user = candidates.filter(is_staff=True).order_by("pk").first()
        if user is None and candidates.count() == 1:
            user = candidates.first()

        if user is not None and user.check_password(password) and self.user_can_authenticate(user):
            return user
        if user is None:
            User().set_password(password)
        return None
