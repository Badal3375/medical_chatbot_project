import json

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.conversations.models import Conversation, Feedback, Message

User = get_user_model()


def make_user(name="badal"):
    return User.objects.create_user(name, f"{name}@example.com", "S7rong-Passw0rd!")


class ModelTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.conv = Conversation.objects.create(user=self.user, title="Fever help")

    def test_defaults_and_url(self):
        self.assertEqual(self.conv.language, "auto")
        self.assertIn(str(self.conv.id), self.conv.get_absolute_url())

    def test_message_ordering(self):
        a = Message.objects.create(conversation=self.conv, role="user", content="one")
        b = Message.objects.create(conversation=self.conv, role="assistant", content="two")
        self.assertEqual(list(self.conv.messages.all()), [a, b])

    def test_one_feedback_per_user_per_message(self):
        m = Message.objects.create(conversation=self.conv, role="assistant", content="x")
        Feedback.objects.create(message=m, user=self.user, rating=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Feedback.objects.create(message=m, user=self.user, rating=-1)

    def test_deleting_conversation_cascades(self):
        Message.objects.create(conversation=self.conv, role="user", content="x")
        self.conv.delete()
        self.assertEqual(Message.objects.count(), 0)


class HistoryAndExportTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.other = make_user("other")
        self.conv = Conversation.objects.create(user=self.user, title="Sleep tips")
        Message.objects.create(conversation=self.conv, role="user", content="How do I sleep better?")
        Message.objects.create(conversation=self.conv, role="assistant", content="Keep a **regular** schedule.")
        self.private = Conversation.objects.create(user=self.other, title="Secret")
        self.client.force_login(self.user)

    def test_history_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("conversations:history")).status_code, 302)

    def test_history_lists_only_own(self):
        r = self.client.get(reverse("conversations:history"))
        self.assertContains(r, "Sleep tips")
        self.assertNotContains(r, "Secret")

    def test_search_matches_title_and_message_content(self):
        self.assertContains(self.client.get(reverse("conversations:history"), {"q": "sleep tips"}), "Sleep tips")
        self.assertContains(self.client.get(reverse("conversations:history"), {"q": "regular"}), "Sleep tips")
        self.assertContains(self.client.get(reverse("conversations:history"), {"q": "zzz"}), "No conversations match")

    def test_export_formats(self):
        url = reverse("conversations:export", args=[self.conv.id])
        txt = self.client.get(url, {"format": "txt"})
        self.assertEqual(txt.status_code, 200)
        self.assertIn("attachment", txt["Content-Disposition"])
        self.assertContains(txt, "How do I sleep better?")
        self.assertContains(txt, "not medical advice")
        md = self.client.get(url, {"format": "md"})
        self.assertContains(md, "# Sleep tips")
        data = json.loads(self.client.get(url, {"format": "json"}).content)
        self.assertEqual(len(data["messages"]), 2)
        self.assertEqual(data["title"], "Sleep tips")

    def test_unknown_export_format_falls_back_to_txt(self):
        r = self.client.get(reverse("conversations:export", args=[self.conv.id]), {"format": "exe"})
        self.assertTrue(r["Content-Disposition"].endswith('.txt"'))

    def test_cannot_export_other_users_conversation(self):
        r = self.client.get(reverse("conversations:export", args=[self.private.id]))
        self.assertEqual(r.status_code, 404)
