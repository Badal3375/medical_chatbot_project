from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from apps.api.serializers import serialize_conversation, serialize_message
from apps.conversations.models import Conversation
from apps.core.languages import AUTO, language_list

from .services.suggestions import get_suggestions


@login_required
@require_GET
def chat(request, pk=None):
    """Chat workspace. Initial data is embedded so the page renders instantly; JS handles the rest."""
    conversation = None
    if pk is not None:
        conversation = get_object_or_404(Conversation, pk=pk, user=request.user)
    preferred = request.user.profile.preferred_language
    conversations = Conversation.objects.filter(user=request.user)[:100]
    initial = {
        "conversations": [serialize_conversation(c) for c in conversations],
        "current": serialize_conversation(conversation) if conversation else None,
        "messages": [serialize_message(m) for m in conversation.messages.all()] if conversation else [],
        "languages": language_list(),
        "default_language": AUTO,
        "preferred_language": preferred,
        "suggestions": {code: get_suggestions(code) for code in ("en", "hi", "es", "fr", "ar")},
        "max_length": settings.MAX_MESSAGE_LENGTH,
    }
    return render(request, "chatbot/chat.html", {"conversation": conversation, "initial": initial})
