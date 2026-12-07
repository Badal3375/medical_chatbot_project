"""Plain-dict serialisers (no DRF dependency)."""
from django.utils import timezone


def _iso(dt):
    return timezone.localtime(dt).isoformat()


def serialize_conversation(conversation):
    return {
        "id": str(conversation.id),
        "title": conversation.title,
        "language": conversation.language,
        "created_at": _iso(conversation.created_at),
        "updated_at": _iso(conversation.updated_at),
        "url": conversation.get_absolute_url(),
    }


def serialize_message(message, feedback_rating=None):
    if feedback_rating is None:
        # Works with prefetched or annotated data; falls back to a query.
        fb = message.feedback.all()
        feedback_rating = fb[0].rating if fb else 0
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "language": message.language,
        "is_emergency": message.is_emergency,
        "created_at": _iso(message.created_at),
        "feedback": feedback_rating,
    }
