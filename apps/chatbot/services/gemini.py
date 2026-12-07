"""Thin wrapper around the official Google Gen AI SDK (``google-genai``)."""
import logging
import time

from django.conf import settings

logger = logging.getLogger(__name__)


class GeminiError(Exception):
    """Raised for any failure talking to Gemini. ``user_message`` is safe to show to users."""

    status_code = 502

    def __init__(self, user_message, *, status_code=None):
        super().__init__(user_message)
        self.user_message = user_message
        if status_code:
            self.status_code = status_code


class GeminiNotConfigured(GeminiError):
    def __init__(self):
        super().__init__(
            "The AI service is not configured yet. Ask the administrator to set GEMINI_API_KEY.",
            status_code=503,
        )


class GeminiService:
    def __init__(self, api_key=None, model=None, client=None, max_retries=2):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL
        self._client = client
        self.max_retries = max_retries

    # -- client -----------------------------------------------------------
    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self.api_key:
            raise GeminiNotConfigured()
        from google import genai
        from google.genai import types

        self._client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=int(settings.GEMINI_TIMEOUT_SECONDS) * 1000),
        )
        return self._client

    # -- request building -------------------------------------------------
    @staticmethod
    def _build_contents(history, user_message):
        from google.genai import types

        contents = []
        for role, text in history:
            contents.append(
                types.Content(role="user" if role == "user" else "model", parts=[types.Part.from_text(text=text)])
            )
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))
        return contents

    @staticmethod
    def _build_config(system_instruction):
        from google.genai import types

        # Health questions often mention sensitive topics, so only block the most severe content.
        categories = [
            types.HarmCategory.HARM_CATEGORY_HARASSMENT,
            types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
            types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
            types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
        ]
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=settings.GEMINI_TEMPERATURE,
            max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
            safety_settings=[
                types.SafetySetting(category=c, threshold=types.HarmBlockThreshold.BLOCK_ONLY_HIGH)
                for c in categories
            ],
        )

    # -- public API -------------------------------------------------------
    def generate_reply(self, history, user_message, system_instruction):
        """Return the model's text answer.

        history: list of (role, text) tuples, role in {"user", "assistant"}.
        """
        client = self._get_client()
        contents = self._build_contents(history, user_message)
        config = self._build_config(system_instruction)

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                response = client.models.generate_content(model=self.model, contents=contents, config=config)
                return self._extract_text(response)
            except GeminiError:
                raise
            except Exception as exc:  # SDK raises google.genai.errors.APIError subclasses and httpx errors
                last_error = exc
                code = getattr(exc, "code", None)
                if code in (500, 502, 503, 504) and attempt < self.max_retries:
                    logger.warning("Gemini transient error %s, retrying (%s/%s)", code, attempt + 1, self.max_retries)
                    time.sleep(1.0 * (attempt + 1))
                    continue
                break
        raise self._translate_error(last_error)

    # -- helpers ----------------------------------------------------------
    @staticmethod
    def _extract_text(response):
        text = getattr(response, "text", None)
        if text and text.strip():
            return text.strip()
        feedback = getattr(response, "prompt_feedback", None)
        if feedback is not None and getattr(feedback, "block_reason", None):
            raise GeminiError(
                "The AI could not answer this message because it was blocked by safety filters. "
                "Please rephrase your question.",
                status_code=422,
            )
        raise GeminiError("The AI returned an empty answer. Please try rephrasing your question.", status_code=502)

    @staticmethod
    def _translate_error(exc):
        code = getattr(exc, "code", None)
        text = str(exc).lower()
        logger.error("Gemini request failed: %s", exc)
        if code == 429 or "quota" in text or "resource_exhausted" in text:
            return GeminiError("The AI service is busy or its quota is exhausted. Please try again shortly.", status_code=429)
        if code in (400, 401, 403) and ("api key" in text or "api_key" in text or code in (401, 403)):
            return GeminiError("The AI service rejected the API key. Please contact the administrator.", status_code=503)
        if code == 404:
            return GeminiError("The configured Gemini model was not found. Please contact the administrator.", status_code=503)
        if "timeout" in text or "timed out" in text:
            return GeminiError("The AI service took too long to respond. Please try again.", status_code=504)
        return GeminiError("The AI service is temporarily unavailable. Please try again in a moment.", status_code=502)


def get_gemini_service():
    return GeminiService()
