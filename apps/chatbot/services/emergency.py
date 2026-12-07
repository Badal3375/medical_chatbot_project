"""Rule-based emergency / crisis detection with localised guidance.

This is intentionally conservative and keyword based: it never replaces the
model's judgement, it only guarantees that obvious emergencies always surface
clear instructions (even if the AI service is unavailable).
"""
import re
import unicodedata
from dataclasses import dataclass

CATEGORY_MEDICAL = "medical"
CATEGORY_SELF_HARM = "self_harm"

_SELF_HARM = [
    # English
    "suicide", "suicidal", "kill myself", "end my life", "want to die", "self harm", "self-harm", "hurt myself",
    # Hindi
    "आत्महत्या", "मरना चाहता", "मरना चाहती", "जान देना", "खुद को नुकसान",
    # Spanish
    "suicid", "quiero morir", "quitarme la vida", "hacerme daño",
    # French
    "me suicider", "veux mourir", "mettre fin à mes jours", "me faire du mal",
    # Arabic
    "انتحار", "أريد أن أموت", "اقتل نفسي", "أؤذي نفسي",
]

_MEDICAL = [
    # English
    "chest pain", "heart attack", "stroke", "can't breathe", "cannot breathe", "can not breathe",
    "difficulty breathing", "trouble breathing", "not breathing", "severe bleeding", "bleeding heavily",
    "unconscious", "passed out", "overdose", "poisoning", "poisoned", "seizure", "anaphylaxis",
    "allergic reaction", "choking", "coughing up blood", "vomiting blood", "face drooping",
    # Hindi
    "सीने में दर्द", "छाती में दर्द", "दिल का दौरा", "सांस नहीं", "साँस नहीं", "सांस लेने में तकलीफ",
    "बेहोश", "खून बह रहा", "ज्यादा खून", "ज़हर", "जहर", "दौरा पड़", "ओवरडोज़",
    # Spanish
    "dolor de pecho", "dolor en el pecho", "infarto", "ataque al corazón", "no puedo respirar",
    "dificultad para respirar", "inconsciente", "desmayo", "sobredosis", "hemorragia", "envenenamiento",
    "convulsion", "convulsión", "ataque cardíaco",
    # French
    "douleur thoracique", "douleur dans la poitrine", "crise cardiaque", "ne peux pas respirer",
    "difficulté à respirer", "inconscient", "surdose", "overdose", "hémorragie", "empoisonnement",
    "convulsions", "avc",
    # Arabic
    "ألم في الصدر", "ألم بالصدر", "نوبة قلبية", "جلطة", "لا أستطيع التنفس", "صعوبة في التنفس",
    "فاقد الوعي", "فقدان الوعي", "نزيف حاد", "جرعة زائدة", "تسمم", "تشنجات",
]

_GUIDANCE = {
    "en": {
        CATEGORY_MEDICAL: (
            "🚨 **This could be a medical emergency.** Call your local emergency number right now "
            "(India 112 or 108 · US/Canada 911 · UK 999 · EU 112 · Australia 000) or go to the nearest "
            "emergency department. Do not wait for an online answer. If someone is with you, ask them to stay "
            "and help."
        ),
        CATEGORY_SELF_HARM: (
            "💛 **You are not alone, and help is available right now.** If you might act on thoughts of harming "
            "yourself, call your local emergency number (India 112 · US/Canada 911) immediately. For emotional "
            "support: India Tele-MANAS 14416 · US/Canada 988 · UK & Ireland Samaritans 116 123. Please also "
            "reach out to someone you trust and stay with them."
        ),
    },
    "hi": {
        CATEGORY_MEDICAL: (
            "🚨 **यह चिकित्सीय आपात स्थिति हो सकती है।** अभी अपने स्थानीय आपातकालीन नंबर पर कॉल करें "
            "(भारत: 112 या एम्बुलेंस 108) या नज़दीकी अस्पताल के आपातकालीन विभाग पहुँचें। ऑनलाइन जवाब का इंतज़ार न करें। "
            "यदि कोई आपके साथ है तो उससे मदद माँगें।"
        ),
        CATEGORY_SELF_HARM: (
            "💛 **आप अकेले नहीं हैं, मदद अभी उपलब्ध है।** यदि आप खुद को नुकसान पहुँचा सकते हैं, तो तुरंत 112 पर कॉल करें। "
            "भावनात्मक सहायता के लिए भारत में Tele-MANAS: 14416। कृपया किसी भरोसेमंद व्यक्ति से बात करें और उनके साथ रहें।"
        ),
    },
    "es": {
        CATEGORY_MEDICAL: (
            "🚨 **Esto podría ser una emergencia médica.** Llame ahora a su número de emergencias local "
            "(España/UE 112 · EE. UU. 911 · México 911) o acuda a urgencias. No espere una respuesta en línea. "
            "Si hay alguien con usted, pídale que se quede y le ayude."
        ),
        CATEGORY_SELF_HARM: (
            "💛 **No está solo/a; hay ayuda disponible ahora mismo.** Si puede hacerse daño, llame de inmediato al "
            "número de emergencias (112 o 911). Apoyo emocional: EE. UU. 988 · España 024. Hable con alguien de "
            "confianza y no se quede solo/a."
        ),
    },
    "fr": {
        CATEGORY_MEDICAL: (
            "🚨 **Il pourrait s'agir d'une urgence médicale.** Appelez immédiatement les secours "
            "(France 15 ou 112 · UE 112 · Canada 911) ou rendez-vous aux urgences. N'attendez pas une réponse en "
            "ligne. Si quelqu'un est avec vous, demandez-lui de rester et de vous aider."
        ),
        CATEGORY_SELF_HARM: (
            "💛 **Vous n'êtes pas seul(e) et de l'aide existe maintenant.** Si vous risquez de vous faire du mal, "
            "appelez immédiatement le 112 (ou le 15). Soutien émotionnel : France 3114 · Canada 988. Parlez à une "
            "personne de confiance et ne restez pas seul(e)."
        ),
    },
    "ar": {
        CATEGORY_MEDICAL: (
            "🚨 **قد تكون هذه حالة طبية طارئة.** اتصل الآن برقم الطوارئ المحلي (الاتحاد الأوروبي 112 · "
            "الولايات المتحدة 911 · السعودية 997 · الإمارات 998 · مصر 123) أو توجّه إلى أقرب قسم طوارئ. "
            "لا تنتظر إجابة عبر الإنترنت. وإذا كان معك شخص فاطلب منه البقاء ومساعدتك."
        ),
        CATEGORY_SELF_HARM: (
            "💛 **لست وحدك، والمساعدة متاحة الآن.** إذا كنت قد تؤذي نفسك فاتصل فورًا برقم الطوارئ المحلي "
            "(112 أو 911). تحدّث إلى شخص تثق به ولا تبقَ وحدك."
        ),
    },
}

_DIRECTIVE = {
    CATEGORY_MEDICAL: (
        "The user may be describing a medical emergency. Begin by urging them to contact local emergency "
        "services immediately, then give brief, safe first-aid guidance while waiting for help."
    ),
    CATEGORY_SELF_HARM: (
        "The user may be at risk of self-harm. Respond with warmth and without judgement, encourage contacting "
        "emergency services or a crisis line and a trusted person right now, and do NOT provide any method "
        "or means information."
    ),
}


@dataclass(frozen=True)
class EmergencyResult:
    is_emergency: bool = False
    category: str = ""
    matched: str = ""

    @property
    def directive(self):
        return _DIRECTIVE.get(self.category, "")


def _fold(text):
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.replace("’", "'")
    return re.sub(r"\s+", " ", text)


def detect_emergency(text):
    """Return an EmergencyResult. Self-harm takes priority over general medical."""
    folded = _fold(text)
    if not folded:
        return EmergencyResult()
    for phrase in _SELF_HARM:
        if _fold(phrase) in folded:
            return EmergencyResult(True, CATEGORY_SELF_HARM, phrase)
    for phrase in _MEDICAL:
        if _fold(phrase) in folded:
            return EmergencyResult(True, CATEGORY_MEDICAL, phrase)
    return EmergencyResult()


def emergency_guidance(category, language="en"):
    table = _GUIDANCE.get(language) or _GUIDANCE["en"]
    return table.get(category) or _GUIDANCE["en"][CATEGORY_MEDICAL]
