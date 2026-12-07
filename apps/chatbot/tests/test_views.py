from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.conversations.models import Conversation, Message

User = get_user_model()


class ChatPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("badal", "b@example.com", "S7rong-Passw0rd!")
        self.other = User.objects.create_user("other", "o@example.com", "S7rong-Passw0rd!")

    def test_requires_login(self):
        r = self.client.get(reverse("chatbot:new"))
        self.assertEqual(r.status_code, 302)

    def test_new_chat_renders_with_initial_data(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("chatbot:new"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="initial-data"')
        self.assertContains(r, "not medical advice")

    def test_existing_conversation_embeds_messages(self):
        conv = Conversation.objects.create(user=self.user, title="Cough")
        Message.objects.create(conversation=conv, role="user", content="I cough a lot")
        self.client.force_login(self.user)
        r = self.client.get(conv.get_absolute_url())
        self.assertContains(r, "I cough a lot")

    def test_cannot_open_other_users_chat(self):
        conv = Conversation.objects.create(user=self.other, title="Private")
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(conv.get_absolute_url()).status_code, 404)

    def test_script_in_message_is_escaped_in_embedded_json(self):
        conv = Conversation.objects.create(user=self.user, title="x")
        Message.objects.create(conversation=conv, role="user", content="</script><script>alert(1)</script>")
        self.client.force_login(self.user)
        r = self.client.get(conv.get_absolute_url())
        self.assertNotContains(r, "</script><script>alert(1)")
