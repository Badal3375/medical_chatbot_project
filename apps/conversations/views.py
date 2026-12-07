from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from .exporters import export_response
from .models import Conversation


@login_required
@require_GET
def history(request):
    """Searchable, paginated list of the signed-in user's conversations."""
    query = request.GET.get("q", "").strip()
    conversations = Conversation.objects.filter(user=request.user).annotate(num_messages=Count("messages"))
    if query:
        conversations = conversations.filter(
            Q(title__icontains=query) | Q(messages__content__icontains=query)
        ).distinct()
    page = Paginator(conversations.order_by("-updated_at"), 12).get_page(request.GET.get("page"))
    return render(request, "conversations/history.html", {"page": page, "query": query})


@login_required
@require_GET
def export(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk, user=request.user)
    return export_response(conversation, request.GET.get("format", "txt"))
