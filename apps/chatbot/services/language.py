"""Automatic language detection.

Script-based detection handles non-Latin languages reliably even for very short
messages. For Latin-script text we rely on ``langdetect`` and fall back to a
default when it is not confident (short inputs like "fever" are ambiguous).
"""
import re

from langdetect import DetectorFactory, LangDetectException, detect_langs

from apps.core.languages import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES

DetectorFactory.seed = 0  # deterministic results

_CODE_ALIASES = {"zh-cn": "zh", "zh-tw": "zh"}
_MIN_CONFIDENCE = 0.6

# (regex, candidate languages in preference order)
_SCRIPTS = [
    ("kana", re.compile(r"[\u3040-\u30ff]"), ["ja"]),
    ("hangul", re.compile(r"[\uac00-\ud7af\u1100-\u11ff]"), ["ko"]),
    ("han", re.compile(r"[\u4e00-\u9fff]"), ["zh", "ja"]),
    ("devanagari", re.compile(r"[\u0900-\u097f]"), ["hi", "mr"]),
    ("bengali", re.compile(r"[\u0980-\u09ff]"), ["bn"]),
    ("gujarati", re.compile(r"[\u0a80-\u0aff]"), ["gu"]),
    ("tamil", re.compile(r"[\u0b80-\u0bff]"), ["ta"]),
    ("telugu", re.compile(r"[\u0c00-\u0c7f]"), ["te"]),
    ("arabic", re.compile(r"[\u0600-\u06ff\u0750-\u077f]"), ["ar", "ur"]),
    ("cyrillic", re.compile(r"[\u0400-\u04ff]"), ["ru"]),
]
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)


def _normalise(code):
    code = (code or "").lower()
    return _CODE_ALIASES.get(code, code)


def _langdetect_top(text):
    try:
        results = detect_langs(text)
    except LangDetectException:
        return None, 0.0
    if not results:
        return None, 0.0
    top = results[0]
    return _normalise(top.lang), top.prob


def detect_language(text, default=DEFAULT_LANGUAGE):
    """Return a supported language code for ``text`` (or ``default``)."""
    text = (text or "").strip()
    if not text or not _LETTER.search(text):
        return default

    # 1. Non-Latin scripts: choose by dominant script.
    best_script, best_count = None, 0
    for _name, pattern, candidates in _SCRIPTS:
        count = len(pattern.findall(text))
        if count > best_count:
            best_script, best_count, best_candidates = _name, count, candidates
    letters = len(_LETTER.findall(text))
    if best_script and best_count >= max(1, letters * 0.3):
        if len(best_candidates) == 1:
            return best_candidates[0]
        guess, prob = _langdetect_top(text)
        if guess in best_candidates and prob >= _MIN_CONFIDENCE:
            return guess
        return best_candidates[0]

    # 2. Latin script: statistical detection.
    guess, prob = _langdetect_top(text)
    if guess in SUPPORTED_LANGUAGES and prob >= _MIN_CONFIDENCE:
        return guess
    return default
