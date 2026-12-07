from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

UserModel = get_user_model()


class EmailOrUsernameBackend(ModelBackend):
    """Authenticate with either the username or the (case-insensitive) email."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(UserModel.USERNAME_FIELD)
        if not username or password is None:
            return None
        username = username.strip()
        users = UserModel._default_manager.filter(username__iexact=username)
        if not users.exists():
            users = UserModel._default_manager.filter(email__iexact=username)
        # Reject ambiguous matches rather than guessing.
        if users.count() != 1:
            UserModel().set_password(password)  # constant-ish timing
            return None
        user = users.first()
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
