from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.chatbot.services.suggestions import get_suggestions
from apps.conversations.models import Conversation, Message
from apps.core.languages import language_choices, language_name


@require_GET
def home(request):
    return render(request, "core/home.html", {"suggestions": get_suggestions("en", 4)})


@login_required
@require_GET
def dashboard(request):
    user = request.user
    conversations = Conversation.objects.filter(user=user)
    recent = conversations.annotate(num_messages=Count("messages"))[:6]
    lang = user.profile.preferred_language
    context = {
        "recent": recent,
        "total_chats": conversations.count(),
        "total_questions": Message.objects.filter(conversation__user=user, role=Message.ROLE_USER).count(),
        "preferred_language": lang,
        "preferred_language_name": language_name(lang),
        "language_choices": language_choices(),
        "suggestions": get_suggestions(lang, 4),
    }
    return render(request, "core/dashboard.html", context)


@require_GET
def disclaimer(request):
    return render(request, "core/disclaimer.html")


@require_GET
def emergency(request):
    return render(request, "core/emergency.html")


def error_404(request, exception=None):
    return render(request, "404.html", status=404)


def error_500(request):
    return render(request, "500.html", status=500)
