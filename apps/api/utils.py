import json
from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse


class BadRequest(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def error_response(message, status=400, **extra):
    return JsonResponse({"error": message, **extra}, status=status)


def api_view(view):
    """Require login (JSON 401 instead of redirect) and convert BadRequest into JSON errors."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error_response("Authentication required.", 401)
        try:
            return view(request, *args, **kwargs)
        except BadRequest as exc:
            return error_response(exc.message, exc.status)

    return wrapper


def parse_json(request):
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise BadRequest("Request body must be valid JSON.")
    if not isinstance(data, dict):
        raise BadRequest("JSON body must be an object.")
    return data


def check_rate_limit(user, scope="chat"):
    """Fixed-window limiter per user. Returns seconds to wait, or 0 if allowed."""
    limit = settings.CHAT_RATE_LIMIT
    window = settings.CHAT_RATE_WINDOW_SECONDS
    if limit <= 0:
        return 0
    key = f"rl:{scope}:{user.pk}"
    added = cache.add(key, 1, timeout=window)
    if added:
        return 0
    try:
        count = cache.incr(key)
    except ValueError:  # key expired between add and incr
        cache.add(key, 1, timeout=window)
        return 0
    return 0 if count <= limit else window
