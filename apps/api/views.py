import logging

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts.models import Profile
from apps.chatbot.services.chat import ChatValidationError, handle_user_message
from apps.chatbot.services.emergency import detect_emergency, emergency_guidance
from apps.chatbot.services.gemini import GeminiError
from apps.chatbot.services.language import detect_language
from apps.chatbot.services.suggestions import get_suggestions
from apps.conversations.models import DEFAULT_TITLE, Conversation, Feedback, Message
from apps.core.languages import DEFAULT_LANGUAGE, is_supported, is_valid_choice, language_list

from .serializers import serialize_conversation, serialize_message
from .utils import BadRequest, api_view, check_rate_limit, error_response, parse_json

logger = logging.getLogger(__name__)


def _own_conversation(request, pk):
    return get_object_or_404(Conversation, pk=pk, user=request.user)


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_GET
def languages(request):
    return JsonResponse({"languages": language_list()})


@api_view
@require_http_methods(["GET", "POST"])
def conversations(request):
    if request.method == "GET":
        qs = Conversation.objects.filter(user=request.user)
        q = request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(messages__content__icontains=q)).distinct()
        return JsonResponse({"conversations": [serialize_conversation(c) for c in qs[:200]]})

    data = parse_json(request)
    language = data.get("language", "auto")
    if not is_valid_choice(language):
        raise BadRequest("Unsupported language.")
    title = str(data.get("title") or DEFAULT_TITLE).strip()[:200] or DEFAULT_TITLE
    conv = Conversation.objects.create(user=request.user, title=title, language=language)
    return JsonResponse({"conversation": serialize_conversation(conv)}, status=201)


@api_view
@require_http_methods(["GET", "PATCH", "DELETE"])
def conversation_detail(request, pk):
    conv = _own_conversation(request, pk)
    if request.method == "GET":
        messages = conv.messages.prefetch_related("feedback")
        return JsonResponse(
            {
                "conversation": serialize_conversation(conv),
                "messages": [
                    serialize_message(m, next((f.rating for f in m.feedback.all() if f.user_id == request.user.id), 0))
                    for m in messages
                ],
            }
        )
    if request.method == "DELETE":
        conv.delete()
        return JsonResponse({"deleted": True})

    data = parse_json(request)
    fields = []
    if "title" in data:
        title = " ".join(str(data["title"]).split())
        if not title:
            raise BadRequest("Title cannot be empty.")
        conv.title = title[:200]
        fields.append("title")
    if "language" in data:
        if not is_valid_choice(data["language"]):
            raise BadRequest("Unsupported language.")
        conv.language = data["language"]
        fields.append("language")
    if not fields:
        raise BadRequest("Nothing to update.")
    conv.save(update_fields=fields + ["updated_at"])
    return JsonResponse({"conversation": serialize_conversation(conv)})


@api_view
@require_POST
def chat_send(request):
    """Send a message. Creates a conversation if ``conversation_id`` is omitted."""
    data = parse_json(request)
    text = data.get("message")
    if not isinstance(text, str):
        raise BadRequest("'message' is required.")
    language = data.get("language")
    if language is not None and not is_valid_choice(language):
        raise BadRequest("Unsupported language.")

    wait = check_rate_limit(request.user)
    if wait:
        response = error_response(
            f"You're sending messages too quickly. Please wait about {wait} seconds.", 429, retry_after=wait
        )
        response["Retry-After"] = str(wait)
        return response

    is_new = False
    conv_id = data.get("conversation_id")
    if conv_id:
        try:
            conversation = Conversation.objects.get(pk=conv_id, user=request.user)
        except (Conversation.DoesNotExist, ValidationError, ValueError, TypeError):
            return error_response("Conversation not found.", 404)
    else:
        conversation = Conversation.objects.create(user=request.user, language=language or "auto")
        is_new = True

    try:
        result = handle_user_message(
            conversation,
            text,
            language=language,
            fallback_language=request.user.profile.preferred_language or DEFAULT_LANGUAGE,
            is_new=is_new,
        )
    except ChatValidationError as exc:
        if is_new:
            conversation.delete()
        return error_response(str(exc), 400)
    except GeminiError as exc:
        return error_response(exc.user_message, exc.status_code)

    return JsonResponse(
        {
            "conversation": serialize_conversation(result.conversation),
            "user_message": serialize_message(result.user_message, 0),
            "assistant_message": serialize_message(result.assistant_message, 0),
            "detected_language": result.language,
            "is_emergency": result.is_emergency,
            "ai_unavailable": result.ai_unavailable,
            "created_conversation": is_new,
        },
        status=201,
    )


@api_view
@require_POST
def message_feedback(request, pk):
    message = get_object_or_404(
        Message, pk=pk, conversation__user=request.user, role=Message.ROLE_ASSISTANT
    )
    data = parse_json(request)
    rating = data.get("rating")
    if rating not in (Feedback.RATING_UP, Feedback.RATING_DOWN, 0):
        raise BadRequest("'rating' must be 1 (helpful), -1 (not helpful) or 0 (clear).")
    if rating == 0:
        Feedback.objects.filter(message=message, user=request.user).delete()
        return JsonResponse({"feedback": 0})
    comment = str(data.get("comment", "")).strip()[:1000]
    fb, _ = Feedback.objects.update_or_create(
        message=message, user=request.user, defaults={"rating": rating, "comment": comment}
    )
    return JsonResponse({"feedback": fb.rating}, status=201)


@api_view
@require_POST
def detect_language_view(request):
    data = parse_json(request)
    text = str(data.get("text", ""))[:2000]
    code = detect_language(text, default=request.user.profile.preferred_language or DEFAULT_LANGUAGE)
    return JsonResponse({"language": code, "emergency": detect_emergency(text).is_emergency})


@api_view
@require_GET
def suggestions(request):
    lang = request.GET.get("lang") or request.user.profile.preferred_language
    if not is_supported(lang):
        lang = DEFAULT_LANGUAGE
    return JsonResponse({"language": lang, "suggestions": get_suggestions(lang)})


@api_view
@require_GET
def emergency_info(request):
    lang = request.GET.get("lang", DEFAULT_LANGUAGE)
    return JsonResponse(
        {
            "medical": emergency_guidance("medical", lang),
            "self_harm": emergency_guidance("self_harm", lang),
        }
    )


@api_view
@require_http_methods(["GET", "PATCH"])
def preferences(request):
    profile = request.user.profile
    if request.method == "PATCH":
        data = parse_json(request)
        fields = []
        if "theme" in data:
            if data["theme"] not in dict(Profile.THEME_CHOICES):
                raise BadRequest("Invalid theme.")
            profile.theme = data["theme"]
            fields.append("theme")
        if "preferred_language" in data:
            if not is_supported(data["preferred_language"]):
                raise BadRequest("Unsupported language.")
            profile.preferred_language = data["preferred_language"]
            fields.append("preferred_language")
        if not fields:
            raise BadRequest("Nothing to update.")
        profile.save(update_fields=fields + ["updated_at"])
    return JsonResponse({"theme": profile.theme, "preferred_language": profile.preferred_language})
