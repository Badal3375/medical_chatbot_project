import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.chatbot.services.gemini import GeminiError
from apps.conversations.models import DEFAULT_TITLE, Conversation, Feedback, Message

User = get_user_model()
GENERATE = "apps.chatbot.services.gemini.GeminiService.generate_reply"


class ApiTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("badal", "b@example.com", "S7rong-Passw0rd!")
        self.other = User.objects.create_user("other", "o@example.com", "S7rong-Passw0rd!")
        self.client.force_login(self.user)

    def post(self, name, data, args=None):
        return self.client.post(reverse(name, args=args), json.dumps(data), content_type="application/json")

    def patch(self, name, data, args=None):
        return self.client.patch(reverse(name, args=args), json.dumps(data), content_type="application/json")


class AuthAndBasicsTests(ApiTestCase):
    def test_health_is_public(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("api:health")).json(), {"status": "ok"})

    def test_endpoints_return_json_401_when_anonymous(self):
        self.client.logout()
        for name in ("api:conversations", "api:suggestions", "api:preferences"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 401, name)
            self.assertIn("error", r.json())

    def test_languages_list(self):
        codes = [l["code"] for l in self.client.get(reverse("api:languages")).json()["languages"]]
        for code in ("en", "hi", "es", "fr", "ar"):
            self.assertIn(code, codes)

    def test_csrf_enforced_for_api_posts(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.user)
        r = c.post(reverse("api:chat_send"), json.dumps({"message": "hi"}), content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_suggestions_follow_language(self):
        r = self.client.get(reverse("api:suggestions"), {"lang": "hi"}).json()
        self.assertEqual(r["language"], "hi")
        self.assertEqual(len(r["suggestions"]), 6)
        self.assertEqual(self.client.get(reverse("api:suggestions"), {"lang": "zz"}).json()["language"], "en")

    def test_detect_language_endpoint(self):
        r = self.post("api:detect_language", {"text": "J'ai mal à la tête depuis hier soir"}).json()
        self.assertEqual(r["language"], "fr")
        self.assertFalse(r["emergency"])
        self.assertTrue(self.post("api:detect_language", {"text": "chest pain"}).json()["emergency"])

    def test_preferences_get_and_patch(self):
        self.assertEqual(self.client.get(reverse("api:preferences")).json()["theme"], "system")
        r = self.patch("api:preferences", {"theme": "dark", "preferred_language": "fr"})
        self.assertEqual(r.json(), {"theme": "dark", "preferred_language": "fr"})
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.theme, "dark")
        self.assertEqual(self.patch("api:preferences", {"theme": "neon"}).status_code, 400)
        self.assertEqual(self.patch("api:preferences", {"preferred_language": "xx"}).status_code, 400)

    def test_emergency_info(self):
        r = self.client.get(reverse("api:emergency"), {"lang": "es"}).json()
        self.assertIn("emergencia", r["medical"])


class ChatSendTests(ApiTestCase):
    @patch(GENERATE, return_value="Rest, fluids and monitor your temperature.")
    def test_first_message_creates_conversation_and_title(self, gen):
        r = self.post("api:chat_send", {"message": "I have a fever since two days, what should I do?"})
        self.assertEqual(r.status_code, 201)
        data = r.json()
        self.assertTrue(data["created_conversation"])
        self.assertEqual(data["detected_language"], "en")
        self.assertEqual(data["assistant_message"]["content"], "Rest, fluids and monitor your temperature.")
        conv = Conversation.objects.get(pk=data["conversation"]["id"])
        self.assertEqual(conv.user, self.user)
        self.assertNotEqual(conv.title, DEFAULT_TITLE)
        self.assertTrue(conv.title.startswith("I have a fever"))
        self.assertEqual(conv.messages.count(), 2)
        history, text, system = gen.call_args.args
        self.assertEqual(history, [])
        self.assertIn("fever", text)
        self.assertIn("English", system)

    @patch(GENERATE, return_value="Respuesta")
    def test_follow_up_sends_history_and_detects_language(self, gen):
        conv = Conversation.objects.create(user=self.user)
        Message.objects.create(conversation=conv, role="user", content="Hello")
        Message.objects.create(conversation=conv, role="assistant", content="Hi!")
        r = self.post("api:chat_send", {"message": "Tengo tos y dolor de garganta desde ayer", "conversation_id": str(conv.id)})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["detected_language"], "es")
        history = gen.call_args.args[0]
        self.assertEqual(history, [("user", "Hello"), ("assistant", "Hi!")])
        self.assertIn("Spanish", gen.call_args.args[2])

    @patch(GENERATE, return_value="Bonjour")
    def test_manual_language_overrides_detection(self, gen):
        r = self.post("api:chat_send", {"message": "I have a headache and feel dizzy today", "language": "fr"})
        self.assertEqual(r.json()["detected_language"], "fr")
        self.assertIn("Reply in French", gen.call_args.args[2])
        conv = Conversation.objects.get(pk=r.json()["conversation"]["id"])
        self.assertEqual(conv.language, "fr")

    @override_settings(CHAT_HISTORY_LIMIT=2)
    @patch(GENERATE, return_value="ok")
    def test_history_is_limited(self, gen):
        conv = Conversation.objects.create(user=self.user)
        for i in range(6):
            Message.objects.create(conversation=conv, role="user" if i % 2 == 0 else "assistant", content=f"m{i}")
        self.post("api:chat_send", {"message": "What about hydration please?", "conversation_id": str(conv.id)})
        self.assertEqual([c for _, c in gen.call_args.args[0]], ["m4", "m5"])

    def test_validation_errors(self):
        self.assertEqual(self.post("api:chat_send", {}).status_code, 400)
        self.assertEqual(self.post("api:chat_send", {"message": "   "}).status_code, 400)
        self.assertEqual(self.post("api:chat_send", {"message": "x" * 5000}).status_code, 400)
        self.assertEqual(self.post("api:chat_send", {"message": "hi there", "language": "klingon"}).status_code, 400)
        r = self.client.post(reverse("api:chat_send"), "not json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Conversation.objects.count(), 0)  # failed requests leave nothing behind

    @patch(GENERATE, return_value="ok")
    def test_cannot_post_into_other_users_conversation(self, gen):
        conv = Conversation.objects.create(user=self.other, title="private")
        r = self.post("api:chat_send", {"message": "hello there doctor", "conversation_id": str(conv.id)})
        self.assertEqual(r.status_code, 404)
        gen.assert_not_called()
        self.assertEqual(conv.messages.count(), 0)

    @patch(GENERATE, return_value="ok")
    def test_bad_conversation_id_is_404_not_500(self, gen):
        r = self.post("api:chat_send", {"message": "hello there doctor", "conversation_id": "not-a-uuid"})
        self.assertEqual(r.status_code, 404)

    @patch(GENERATE, side_effect=GeminiError("The AI service is busy.", status_code=429))
    def test_gemini_failure_rolls_back_cleanly(self, gen):
        r = self.post("api:chat_send", {"message": "What helps with a sore throat?"})
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()["error"], "The AI service is busy.")
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    @patch(GENERATE, side_effect=GeminiError("down", status_code=502))
    def test_gemini_failure_keeps_existing_conversation(self, gen):
        conv = Conversation.objects.create(user=self.user, title="Keep me")
        self.post("api:chat_send", {"message": "What helps with a sore throat?", "conversation_id": str(conv.id)})
        self.assertTrue(Conversation.objects.filter(pk=conv.pk).exists())
        self.assertEqual(conv.messages.count(), 0)

    @patch(GENERATE, return_value="Here is general first-aid information.")
    def test_emergency_prepends_guidance(self, gen):
        r = self.post("api:chat_send", {"message": "I have severe chest pain and cannot breathe"})
        data = r.json()
        self.assertTrue(data["is_emergency"])
        content = data["assistant_message"]["content"]
        self.assertTrue(content.startswith("🚨"))
        self.assertIn("first-aid", content)
        self.assertIn("urging them to contact local emergency services", gen.call_args.args[2])

    @patch(GENERATE, side_effect=GeminiError("down", status_code=503))
    def test_emergency_still_answers_when_ai_is_down(self, gen):
        r = self.post("api:chat_send", {"message": "मुझे सीने में दर्द हो रहा है"})
        self.assertEqual(r.status_code, 201)
        data = r.json()
        self.assertTrue(data["ai_unavailable"])
        self.assertIn("112", data["assistant_message"]["content"])
        self.assertEqual(data["detected_language"], "hi")

    @override_settings(CHAT_RATE_LIMIT=2, CHAT_RATE_WINDOW_SECONDS=60)
    @patch(GENERATE, return_value="ok")
    def test_rate_limit(self, gen):
        codes = [self.post("api:chat_send", {"message": f"Question number {i} about sleep"}).status_code for i in range(3)]
        self.assertEqual(codes, [201, 201, 429])

    @patch(GENERATE, return_value="ok")
    def test_html_in_user_message_is_stored_verbatim_not_executed(self, gen):
        r = self.post("api:chat_send", {"message": "<img src=x onerror=alert(1)> is this a rash?"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r["Content-Type"], "application/json")


class ConversationEndpointTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.conv = Conversation.objects.create(user=self.user, title="Asthma")
        self.msg = Message.objects.create(conversation=self.conv, role="assistant", content="Use your inhaler as prescribed.")
        self.foreign = Conversation.objects.create(user=self.other, title="Foreign")

    def test_list_only_own_and_search(self):
        titles = [c["title"] for c in self.client.get(reverse("api:conversations")).json()["conversations"]]
        self.assertEqual(titles, ["Asthma"])
        found = self.client.get(reverse("api:conversations"), {"q": "inhaler"}).json()["conversations"]
        self.assertEqual(len(found), 1)

    def test_create_conversation(self):
        r = self.post("api:conversations", {"title": "Diet", "language": "hi"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["conversation"]["language"], "hi")
        self.assertEqual(self.post("api:conversations", {"language": "xx"}).status_code, 400)

    def test_detail_returns_messages_with_feedback(self):
        Feedback.objects.create(message=self.msg, user=self.user, rating=1)
        data = self.client.get(reverse("api:conversation_detail", args=[self.conv.id])).json()
        self.assertEqual(data["messages"][0]["feedback"], 1)

    def test_rename_and_language_update(self):
        r = self.patch("api:conversation_detail", {"title": "  Asthma   plan  ", "language": "es"}, [self.conv.id])
        self.assertEqual(r.status_code, 200)
        self.conv.refresh_from_db()
        self.assertEqual(self.conv.title, "Asthma plan")
        self.assertEqual(self.conv.language, "es")

    def test_rename_validation(self):
        self.assertEqual(self.patch("api:conversation_detail", {"title": "   "}, [self.conv.id]).status_code, 400)
        self.assertEqual(self.patch("api:conversation_detail", {}, [self.conv.id]).status_code, 400)
        self.assertEqual(self.patch("api:conversation_detail", {"language": "xx"}, [self.conv.id]).status_code, 400)

    def test_delete(self):
        r = self.client.delete(reverse("api:conversation_detail", args=[self.conv.id]))
        self.assertEqual(r.json(), {"deleted": True})
        self.assertFalse(Conversation.objects.filter(pk=self.conv.pk).exists())
        self.assertEqual(Message.objects.filter(pk=self.msg.pk).count(), 0)

    def test_other_users_conversation_is_invisible(self):
        url = reverse("api:conversation_detail", args=[self.foreign.id])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.patch("api:conversation_detail", {"title": "hax"}, [self.foreign.id]).status_code, 404)
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.title, "Foreign")


class FeedbackTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.conv = Conversation.objects.create(user=self.user)
        self.user_msg = Message.objects.create(conversation=self.conv, role="user", content="q")
        self.bot_msg = Message.objects.create(conversation=self.conv, role="assistant", content="a")

    def test_thumbs_up_then_change_then_clear(self):
        self.assertEqual(self.post("api:message_feedback", {"rating": 1}, [self.bot_msg.id]).status_code, 201)
        self.post("api:message_feedback", {"rating": -1, "comment": "Too vague"}, [self.bot_msg.id])
        fb = Feedback.objects.get()
        self.assertEqual((fb.rating, fb.comment), (-1, "Too vague"))
        self.post("api:message_feedback", {"rating": 0}, [self.bot_msg.id])
        self.assertEqual(Feedback.objects.count(), 0)

    def test_invalid_rating(self):
        self.assertEqual(self.post("api:message_feedback", {"rating": 5}, [self.bot_msg.id]).status_code, 400)

    def test_only_assistant_messages_of_own_chats(self):
        self.assertEqual(self.post("api:message_feedback", {"rating": 1}, [self.user_msg.id]).status_code, 404)
        foreign = Message.objects.create(
            conversation=Conversation.objects.create(user=self.other), role="assistant", content="z"
        )
        self.assertEqual(self.post("api:message_feedback", {"rating": 1}, [foreign.id]).status_code, 404)
