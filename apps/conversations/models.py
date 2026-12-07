import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse

DEFAULT_TITLE = "New conversation"


class Conversation(models.Model):
    """A chat thread. UUID keys keep URLs unguessable; access is also always user-scoped."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=200, default=DEFAULT_TITLE)
    language = models.CharField(
        max_length=10, default="auto", help_text="'auto' or a supported language code."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"])]

    def __str__(self):
        return f"{self.title} ({self.user})"

    def get_absolute_url(self):
        return reverse("chatbot:chat", args=[self.id])

    @property
    def message_count(self):
        return self.messages.count()


class Message(models.Model):
    ROLE_USER = "user"
    ROLE_ASSISTANT = "assistant"
    ROLE_CHOICES = [(ROLE_USER, "User"), (ROLE_ASSISTANT, "Assistant")]

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    language = models.CharField(max_length=10, blank=True, help_text="Language detected/used for this message.")
    is_emergency = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"])]

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"


class Feedback(models.Model):
    """Thumbs up/down (with optional comment) on an assistant answer."""

    RATING_UP = 1
    RATING_DOWN = -1
    RATING_CHOICES = [(RATING_UP, "Helpful"), (RATING_DOWN, "Not helpful")]

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="feedback")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="feedback")
    rating = models.SmallIntegerField(choices=RATING_CHOICES)
    comment = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["message", "user"], name="one_feedback_per_user_message")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_rating_display()} on message {self.message_id}"
