from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.conversations.models import Conversation, Message
from apps.core import languages

User = get_user_model()


class PublicPageTests(TestCase):
    def test_home(self):
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "MediCare AI")

    def test_disclaimer_and_emergency_pages(self):
        self.assertContains(self.client.get(reverse("core:disclaimer")), "not a doctor")
        r = self.client.get(reverse("core:emergency"))
        self.assertContains(r, "112")
        self.assertContains(r, "14416")

    def test_custom_404(self):
        r = self.client.get("/definitely/not/here/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "could not find that page", status_code=404)

    def test_footer_disclaimer_present(self):
        self.assertContains(self.client.get(reverse("core:home")), "not a doctor")


class DashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("badal", "b@example.com", "S7rong-Passw0rd!", first_name="Badal")

    def test_requires_login(self):
        r = self.client.get(reverse("core:dashboard"))
        self.assertEqual(r.status_code, 302)

    def test_shows_stats_recent_and_language(self):
        conv = Conversation.objects.create(user=self.user, title="Migraine triggers")
        Message.objects.create(conversation=conv, role="user", content="q")
        Message.objects.create(conversation=conv, role="assistant", content="a")
        other = User.objects.create_user("o", "o@example.com", "S7rong-Passw0rd!")
        Conversation.objects.create(user=other, title="Not mine")
        self.client.force_login(self.user)
        r = self.client.get(reverse("core:dashboard"))
        self.assertContains(r, "Hello, Badal")
        self.assertContains(r, "Migraine triggers")
        self.assertNotContains(r, "Not mine")
        self.assertEqual(r.context["total_chats"], 1)
        self.assertEqual(r.context["total_questions"], 1)
        self.assertEqual(r.context["preferred_language_name"], "English")

    def test_dark_theme_preference_rendered(self):
        self.user.profile.theme = "dark"
        self.user.profile.save()
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("core:dashboard")), "pref = auth ? 'dark'")


class LanguageHelperTests(TestCase):
    def test_required_languages_supported(self):
        for code in ("en", "hi", "es", "fr", "ar"):
            self.assertIn(code, languages.SUPPORTED_LANGUAGES)

    def test_rtl_flags(self):
        self.assertTrue(languages.is_rtl("ar"))
        self.assertTrue(languages.is_rtl("ur"))
        self.assertFalse(languages.is_rtl("en"))

    def test_valid_choice(self):
        self.assertTrue(languages.is_valid_choice("auto"))
        self.assertTrue(languages.is_valid_choice("fr"))
        self.assertFalse(languages.is_valid_choice("xx"))

    def test_choices_include_auto_when_asked(self):
        self.assertEqual(languages.language_choices(include_auto=True)[0][0], "auto")
