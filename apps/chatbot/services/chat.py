"""Orchestrates one chat turn: language, safety checks, Gemini call, persistence."""
import logging
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction

from apps.conversations.models import DEFAULT_TITLE, Conversation, Message
from apps.core.languages import AUTO, DEFAULT_LANGUAGE, is_valid_choice

from .emergency import detect_emergency, emergency_guidance
from .gemini import GeminiError, get_gemini_service
from .language import detect_language
from .prompts import build_system_prompt

logger = logging.getLogger(__name__)


class ChatValidationError(Exception):
    pass


@dataclass
class ChatResult:
    conversation: Conversation
    user_message: Message
    assistant_message: Message
    language: str
    is_emergency: bool
    ai_unavailable: bool = False
    ai_error: str = ""


def make_title(text, limit=60):
    title = " ".join(text.split())
    return title if len(title) <= limit else title[: limit - 1].rstrip() + "…"


def validate_message(text):
    text = (text or "").strip()
    if not text:
        raise ChatValidationError("Please type a message.")
    if len(text) > settings.MAX_MESSAGE_LENGTH:
        raise ChatValidationError(f"Message is too long (maximum {settings.MAX_MESSAGE_LENGTH} characters).")
    return text


def _history_for(conversation, exclude_id):
    limit = settings.CHAT_HISTORY_LIMIT
    qs = conversation.messages.exclude(pk=exclude_id).order_by("-created_at", "-id")[:limit]
    return [(m.role, m.content) for m in reversed(list(qs))]


def handle_user_message(conversation, text, language=None, fallback_language=DEFAULT_LANGUAGE, is_new=False):
    """Process one user message and return a ChatResult.

    Raises ChatValidationError (bad input) or GeminiError (AI failure, non-emergency).
    On GeminiError nothing is saved for this turn (and a just-created conversation is removed),
    so the client can safely retry.
    """
    text = validate_message(text)
    setting = language if language and is_valid_choice(language) else conversation.language
    if not is_valid_choice(setting):
        setting = AUTO

    detected = detect_language(text, default=fallback_language)
    reply_language = detected if setting == AUTO else setting
    emergency = detect_emergency(text)

    with transaction.atomic():
        user_message = Message.objects.create(
            conversation=conversation, role=Message.ROLE_USER, content=text, language=detected,
            is_emergency=emergency.is_emergency,
        )

    history = _history_for(conversation, user_message.pk)
    system_prompt = build_system_prompt(reply_language, setting, emergency.directive)

    ai_unavailable, ai_error, answer = False, "", ""
    try:
        answer = get_gemini_service().generate_reply(history, text, system_prompt)
    except GeminiError as exc:
        if not emergency.is_emergency:
            user_message.delete()
            if is_new:
                conversation.delete()
            raise
        # In an emergency, never leave the user without guidance even if the AI is down.
        ai_unavailable, ai_error = True, exc.user_message
        logger.warning("Gemini unavailable during emergency message; returning static guidance")

    if emergency.is_emergency:
        guidance = emergency_guidance(emergency.category, reply_language)
        content = guidance if ai_unavailable else f"{guidance}\n\n---\n\n{answer}"
    else:
        content = answer

    assistant_message = Message.objects.create(
        conversation=conversation, role=Message.ROLE_ASSISTANT, content=content, language=reply_language,
        is_emergency=emergency.is_emergency,
    )

    update_fields = ["updated_at"]
    if conversation.title == DEFAULT_TITLE:
        conversation.title = make_title(text)
        update_fields.append("title")
    if setting != conversation.language:
        conversation.language = setting
        update_fields.append("language")
    conversation.save(update_fields=update_fields)

    return ChatResult(
        conversation=conversation,
        user_message=user_message,
        assistant_message=assistant_message,
        language=reply_language,
        is_emergency=emergency.is_emergency,
        ai_unavailable=ai_unavailable,
        ai_error=ai_error,
    )
