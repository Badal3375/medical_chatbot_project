"""Languages supported by the chatbot (for detection and manual selection)."""

AUTO = "auto"

SUPPORTED_LANGUAGES = {
    "en": {"name": "English", "native": "English", "rtl": False},
    "hi": {"name": "Hindi", "native": "हिन्दी", "rtl": False},
    "es": {"name": "Spanish", "native": "Español", "rtl": False},
    "fr": {"name": "French", "native": "Français", "rtl": False},
    "ar": {"name": "Arabic", "native": "العربية", "rtl": True},
    "de": {"name": "German", "native": "Deutsch", "rtl": False},
    "pt": {"name": "Portuguese", "native": "Português", "rtl": False},
    "it": {"name": "Italian", "native": "Italiano", "rtl": False},
    "ru": {"name": "Russian", "native": "Русский", "rtl": False},
    "zh": {"name": "Chinese", "native": "中文", "rtl": False},
    "ja": {"name": "Japanese", "native": "日本語", "rtl": False},
    "ko": {"name": "Korean", "native": "한국어", "rtl": False},
    "tr": {"name": "Turkish", "native": "Türkçe", "rtl": False},
    "id": {"name": "Indonesian", "native": "Bahasa Indonesia", "rtl": False},
    "bn": {"name": "Bengali", "native": "বাংলা", "rtl": False},
    "ta": {"name": "Tamil", "native": "தமிழ்", "rtl": False},
    "te": {"name": "Telugu", "native": "తెలుగు", "rtl": False},
    "mr": {"name": "Marathi", "native": "मराठी", "rtl": False},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "rtl": False},
    "ur": {"name": "Urdu", "native": "اردو", "rtl": True},
}

DEFAULT_LANGUAGE = "en"


def is_supported(code):
    return code in SUPPORTED_LANGUAGES


def is_valid_choice(code):
    """A valid chat language setting: a supported code or 'auto'."""
    return code == AUTO or code in SUPPORTED_LANGUAGES


def language_name(code):
    return SUPPORTED_LANGUAGES.get(code, SUPPORTED_LANGUAGES[DEFAULT_LANGUAGE])["name"]


def is_rtl(code):
    return SUPPORTED_LANGUAGES.get(code, {}).get("rtl", False)


def language_choices(include_auto=False):
    """(code, 'English - English') tuples for forms."""
    choices = [(AUTO, "Auto-detect")] if include_auto else []
    for code, info in SUPPORTED_LANGUAGES.items():
        label = info["name"] if info["name"] == info["native"] else f"{info['name']} ({info['native']})"
        choices.append((code, label))
    return choices


def language_list():
    """JSON-friendly list of supported languages."""
    return [
        {"code": code, "name": info["name"], "native": info["native"], "rtl": info["rtl"]}
        for code, info in SUPPORTED_LANGUAGES.items()
    ]
