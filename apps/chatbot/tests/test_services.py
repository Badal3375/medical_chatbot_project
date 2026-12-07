from types import SimpleNamespace
from unittest.mock import MagicMock

from django.test import SimpleTestCase, override_settings

from apps.chatbot.services.emergency import (
    CATEGORY_MEDICAL, CATEGORY_SELF_HARM, detect_emergency, emergency_guidance,
)
from apps.chatbot.services.gemini import GeminiError, GeminiNotConfigured, GeminiService
from apps.chatbot.services.language import detect_language
from apps.chatbot.services.prompts import build_system_prompt
from apps.chatbot.services.suggestions import get_suggestions


class LanguageDetectionTests(SimpleTestCase):
    def test_detects_supported_languages(self):
        samples = {
            "en": "I have had a headache and a mild fever since yesterday morning",
            "hi": "मुझे दो दिन से सिर दर्द और बुखार है",
            "es": "Tengo dolor de garganta y tos desde hace tres días",
            "fr": "J'ai mal à la gorge et de la toux depuis trois jours",
            "ar": "أعاني من صداع وحمى منذ يومين",
            "zh": "我头痛已经两天了",
            "ja": "二日前から頭が痛くて熱があります",
            "ko": "이틀 전부터 머리가 아프고 열이 납니다",
            "ru": "У меня болит голова и повышенная температура уже два дня",
            "bn": "আমার দুই দিন ধরে জ্বর আছে",
            "ta": "எனக்கு இரண்டு நாட்களாக காய்ச்சல் உள்ளது",
            "de": "Ich habe seit drei Tagen Halsschmerzen und Husten",
        }
        for code, text in samples.items():
            with self.subTest(code=code):
                self.assertEqual(detect_language(text), code)

    def test_short_ambiguous_text_uses_default(self):
        self.assertEqual(detect_language("ok", default="hi"), "hi")
        self.assertEqual(detect_language("", default="fr"), "fr")
        self.assertEqual(detect_language("12345 !!!", default="es"), "es")

    def test_urdu_vs_arabic(self):
        self.assertEqual(detect_language("مجھے دو دن سے بخار اور کھانسی ہے اور سر میں درد ہے"), "ur")


class EmergencyTests(SimpleTestCase):
    def test_detects_medical_emergencies_in_multiple_languages(self):
        for text in [
            "I have severe chest pain and cannot breathe",
            "मुझे सीने में दर्द हो रहा है",
            "Tengo dolor de pecho muy fuerte",
            "J'ai une douleur thoracique intense",
            "عندي ألم في الصدر",
        ]:
            with self.subTest(text=text):
                result = detect_emergency(text)
                self.assertTrue(result.is_emergency)
                self.assertEqual(result.category, CATEGORY_MEDICAL)

    def test_self_harm_takes_priority(self):
        result = detect_emergency("I want to die and I took an overdose")
        self.assertEqual(result.category, CATEGORY_SELF_HARM)
        self.assertIn("do NOT provide", result.directive)

    def test_ordinary_question_is_not_emergency(self):
        self.assertFalse(detect_emergency("What is a healthy breakfast?").is_emergency)
        self.assertFalse(detect_emergency("").is_emergency)

    def test_guidance_localised_with_english_fallback(self):
        self.assertIn("112", emergency_guidance(CATEGORY_MEDICAL, "hi"))
        self.assertIn("🚨", emergency_guidance(CATEGORY_MEDICAL, "de"))  # falls back to English
        self.assertIn("14416", emergency_guidance(CATEGORY_SELF_HARM, "en"))


class PromptAndSuggestionTests(SimpleTestCase):
    def test_auto_prompt_mentions_detected_language(self):
        p = build_system_prompt("fr", "auto")
        self.assertIn("French", p)
        self.assertIn("same language", p)

    def test_forced_language_prompt(self):
        p = build_system_prompt("es", "es", "Be careful.")
        self.assertIn("Reply in Spanish", p)
        self.assertIn("Priority instruction: Be careful.", p)

    def test_system_prompt_contains_safety_rules(self):
        self.assertIn("NOT a doctor", build_system_prompt("en", "auto"))

    def test_suggestions_fallback(self):
        self.assertEqual(len(get_suggestions("hi")), 6)
        self.assertEqual(get_suggestions("xx"), get_suggestions("en"))
        self.assertEqual(len(get_suggestions("en", 3)), 3)


def fake_client(response=None, error=None):
    client = MagicMock()
    if error is not None:
        client.models.generate_content.side_effect = error
    else:
        client.models.generate_content.return_value = response
    return client


class ApiError(Exception):
    def __init__(self, code, message="boom"):
        super().__init__(message)
        self.code = code


@override_settings(GEMINI_MODEL="gemini-test", GEMINI_TEMPERATURE=0.2, GEMINI_MAX_OUTPUT_TOKENS=256)
class GeminiServiceTests(SimpleTestCase):
    def test_missing_key_raises_not_configured(self):
        with self.assertRaises(GeminiNotConfigured) as ctx:
            GeminiService(api_key="").generate_reply([], "hi", "sys")
        self.assertEqual(ctx.exception.status_code, 503)

    def test_returns_stripped_text_and_builds_request(self):
        client = fake_client(SimpleNamespace(text="  Drink water.  ", prompt_feedback=None))
        svc = GeminiService(api_key="k", client=client)
        out = svc.generate_reply([("user", "hello"), ("assistant", "hi")], "I am thirsty", "SYSTEM")
        self.assertEqual(out, "Drink water.")
        kwargs = client.models.generate_content.call_args.kwargs
        self.assertEqual(kwargs["model"], "gemini-test")
        roles = [c.role for c in kwargs["contents"]]
        self.assertEqual(roles, ["user", "model", "user"])
        self.assertEqual(kwargs["contents"][-1].parts[0].text, "I am thirsty")
        self.assertEqual(kwargs["config"].system_instruction, "SYSTEM")
        self.assertEqual(kwargs["config"].max_output_tokens, 256)
        self.assertEqual(len(kwargs["config"].safety_settings), 4)

    def test_empty_answer_raises(self):
        client = fake_client(SimpleNamespace(text=None, prompt_feedback=None))
        with self.assertRaises(GeminiError):
            GeminiService(api_key="k", client=client).generate_reply([], "hi", "s")

    def test_blocked_prompt_raises_422(self):
        client = fake_client(SimpleNamespace(text=None, prompt_feedback=SimpleNamespace(block_reason="SAFETY")))
        with self.assertRaises(GeminiError) as ctx:
            GeminiService(api_key="k", client=client).generate_reply([], "hi", "s")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_error_translation(self):
        cases = [(429, 429), (401, 503), (403, 503), (404, 503)]
        for code, expected in cases:
            with self.subTest(code=code):
                svc = GeminiService(api_key="k", client=fake_client(error=ApiError(code)), max_retries=0)
                with self.assertRaises(GeminiError) as ctx:
                    svc.generate_reply([], "hi", "s")
                self.assertEqual(ctx.exception.status_code, expected)

    def test_transient_error_is_retried_then_succeeds(self):
        client = MagicMock()
        client.models.generate_content.side_effect = [ApiError(503), SimpleNamespace(text="ok", prompt_feedback=None)]
        svc = GeminiService(api_key="k", client=client, max_retries=1)
        from unittest.mock import patch
        with patch("apps.chatbot.services.gemini.time.sleep"):
            self.assertEqual(svc.generate_reply([], "hi", "s"), "ok")
        self.assertEqual(client.models.generate_content.call_count, 2)

    def test_unknown_error_is_generic_and_does_not_leak_details(self):
        svc = GeminiService(api_key="k", client=fake_client(error=RuntimeError("secret-internal")), max_retries=0)
        with self.assertRaises(GeminiError) as ctx:
            svc.generate_reply([], "hi", "s")
        self.assertNotIn("secret-internal", ctx.exception.user_message)
