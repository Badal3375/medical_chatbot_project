"""Build downloadable exports of a conversation (txt, markdown, json)."""
import json
import re

from django.http import HttpResponse
from django.utils import timezone

from apps.core.languages import language_name

DISCLAIMER = (
    "This conversation contains AI-generated general health information. It is not medical advice, "
    "diagnosis or treatment. In an emergency, contact your local emergency services."
)

FORMATS = {"txt": "text/plain", "md": "text/markdown", "json": "application/json"}


def _stamp(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


def _speaker(message):
    return "You" if message.role == "user" else "MediCare AI"


def build_text(conversation, messages):
    lines = [conversation.title, "=" * len(conversation.title), f"Exported: {_stamp(timezone.now())}", ""]
    for m in messages:
        lines.append(f"[{_stamp(m.created_at)}] {_speaker(m)}:")
        lines.append(m.content)
        lines.append("")
    lines += ["-" * 40, DISCLAIMER]
    return "\n".join(lines)


def build_markdown(conversation, messages):
    lines = [f"# {conversation.title}", "", f"*Exported {_stamp(timezone.now())}*", ""]
    for m in messages:
        lines.append(f"### {_speaker(m)} · {_stamp(m.created_at)}")
        lines.append("")
        lines.append(m.content)
        lines.append("")
    lines += ["---", f"> {DISCLAIMER}"]
    return "\n".join(lines)


def build_json(conversation, messages):
    data = {
        "id": str(conversation.id),
        "title": conversation.title,
        "language": conversation.language,
        "language_name": language_name(conversation.language) if conversation.language != "auto" else "Auto-detect",
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
        "disclaimer": DISCLAIMER,
        "messages": [
            {
                "role": m.role,
                "content": m.content,
                "language": m.language,
                "is_emergency": m.is_emergency,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def safe_filename(title, ext):
    base = re.sub(r"[^\w\-]+", "_", title, flags=re.UNICODE).strip("_")[:50] or "conversation"
    return f"{base}.{ext}"


def export_response(conversation, fmt="txt"):
    fmt = fmt if fmt in FORMATS else "txt"
    messages = list(conversation.messages.all())
    builder = {"txt": build_text, "md": build_markdown, "json": build_json}[fmt]
    response = HttpResponse(builder(conversation, messages), content_type=f"{FORMATS[fmt]}; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{safe_filename(conversation.title, fmt)}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response
