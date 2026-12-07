from django.contrib import admin

from .models import Conversation, Feedback, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ("role", "content", "language", "is_emergency", "created_at")
    readonly_fields = ("created_at",)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "language", "created_at", "updated_at")
    list_filter = ("language",)
    search_fields = ("title", "user__username", "user__email")
    inlines = [MessageInline]


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("message", "user", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("comment", "user__username")
