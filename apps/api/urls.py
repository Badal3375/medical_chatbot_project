from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("health/", views.health, name="health"),
    path("languages/", views.languages, name="languages"),
    path("conversations/", views.conversations, name="conversations"),
    path("conversations/<uuid:pk>/", views.conversation_detail, name="conversation_detail"),
    path("chat/", views.chat_send, name="chat_send"),
    path("messages/<int:pk>/feedback/", views.message_feedback, name="message_feedback"),
    path("detect-language/", views.detect_language_view, name="detect_language"),
    path("suggestions/", views.suggestions, name="suggestions"),
    path("emergency/", views.emergency_info, name="emergency"),
    path("preferences/", views.preferences, name="preferences"),
]
