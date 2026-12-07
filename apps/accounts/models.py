from django.conf import settings
from django.db import models

from apps.core.languages import DEFAULT_LANGUAGE, language_choices


class Profile(models.Model):
    """Extra, non-sensitive preferences and details for a user."""

    THEME_LIGHT = "light"
    THEME_DARK = "dark"
    THEME_SYSTEM = "system"
    THEME_CHOICES = [
        (THEME_SYSTEM, "Match my device"),
        (THEME_LIGHT, "Light"),
        (THEME_DARK, "Dark"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    preferred_language = models.CharField(
        max_length=10, choices=language_choices(), default=DEFAULT_LANGUAGE
    )
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default=THEME_SYSTEM)
    bio = models.CharField(max_length=300, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    country = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.user}"
