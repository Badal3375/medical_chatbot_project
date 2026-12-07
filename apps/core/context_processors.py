from .languages import language_list

EMERGENCY_NUMBERS = [
    {"region": "India", "number": "112", "note": "National emergency (ambulance 108)"},
    {"region": "USA / Canada", "number": "911", "note": "Emergency services"},
    {"region": "United Kingdom", "number": "999", "note": "Emergency services"},
    {"region": "European Union", "number": "112", "note": "Emergency services"},
    {"region": "Australia", "number": "000", "note": "Emergency services"},
]


def site(request):
    """Variables available in every template."""
    theme = "system"
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        profile = getattr(user, "profile", None)
        if profile is not None:
            theme = profile.theme
    return {
        "SITE_NAME": "MediCare AI",
        "THEME_PREF": theme,
        "LANGUAGE_LIST": language_list(),
        "EMERGENCY_NUMBERS": EMERGENCY_NUMBERS,
    }
