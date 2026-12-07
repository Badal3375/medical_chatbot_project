from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

REG = {
    "first_name": "Asha", "last_name": "Rao", "username": "asha", "email": "Asha@Example.com",
    "preferred_language": "hi", "password1": "S7rong-Passw0rd!", "password2": "S7rong-Passw0rd!",
}


class RegistrationTests(TestCase):
    def test_register_creates_user_profile_and_logs_in(self):
        response = self.client.post(reverse("accounts:register"), REG)
        self.assertRedirects(response, reverse("core:dashboard"))
        user = User.objects.get(username="asha")
        self.assertEqual(user.email, "asha@example.com")  # normalised to lower case
        self.assertEqual(user.profile.preferred_language, "hi")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_duplicate_email_rejected_case_insensitively(self):
        User.objects.create_user("other", "asha@example.com", "pw12345678!")
        response = self.client.post(reverse("accounts:register"), REG)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertFalse(User.objects.filter(username="asha").exists())

    def test_weak_password_rejected(self):
        data = {**REG, "password1": "12345678", "password2": "12345678"}
        response = self.client.post(reverse("accounts:register"), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="asha").exists())

    def test_profile_created_by_signal_for_any_user(self):
        user = User.objects.create_user("x", "x@example.com", "pw12345678!")
        self.assertTrue(hasattr(user, "profile"))


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("badal", "badal@example.com", "S7rong-Passw0rd!")

    def test_login_with_username(self):
        r = self.client.post(reverse("accounts:login"), {"username": "badal", "password": "S7rong-Passw0rd!"})
        self.assertRedirects(r, reverse("core:dashboard"))

    def test_login_with_email_any_case(self):
        r = self.client.post(reverse("accounts:login"), {"username": "BADAL@example.com", "password": "S7rong-Passw0rd!"})
        self.assertRedirects(r, reverse("core:dashboard"))

    def test_wrong_password_fails(self):
        r = self.client.post(reverse("accounts:login"), {"username": "badal", "password": "nope"})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        r = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(r, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_redirects_to_next(self):
        r = self.client.post(
            reverse("accounts:login") + "?next=/history/", {"username": "badal", "password": "S7rong-Passw0rd!", "next": "/history/"}
        )
        self.assertRedirects(r, "/history/")


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("badal", "badal@example.com", "S7rong-Passw0rd!")
        self.client.force_login(self.user)

    def test_profile_requires_login(self):
        self.client.logout()
        r = self.client.get(reverse("accounts:profile"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("accounts:login"), r["Location"])

    def test_update_profile(self):
        data = {
            "u-first_name": "Badal", "u-last_name": "Singh", "u-email": "new@example.com",
            "p-preferred_language": "es", "p-theme": "dark", "p-date_of_birth": "2002-05-01",
            "p-country": "India", "p-bio": "Hello",
        }
        r = self.client.post(reverse("accounts:profile"), data)
        self.assertRedirects(r, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")
        self.assertEqual(self.user.profile.preferred_language, "es")
        self.assertEqual(self.user.profile.theme, "dark")

    def test_cannot_take_another_users_email(self):
        User.objects.create_user("other", "taken@example.com", "pw12345678!")
        data = {"u-first_name": "B", "u-last_name": "S", "u-email": "taken@example.com",
                "p-preferred_language": "en", "p-theme": "system"}
        r = self.client.post(reverse("accounts:profile"), data)
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "badal@example.com")

    def test_change_password(self):
        r = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": "S7rong-Passw0rd!", "new_password1": "An0ther-Str0ng-Pw", "new_password2": "An0ther-Str0ng-Pw"},
        )
        self.assertRedirects(r, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("An0ther-Str0ng-Pw"))


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("badal", "badal@example.com", "S7rong-Passw0rd!")

    def test_full_reset_flow(self):
        r = self.client.post(reverse("accounts:password_reset"), {"email": "badal@example.com"})
        self.assertRedirects(r, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Reset your MediCare AI password", mail.outbox[0].subject)
        link = [line for line in mail.outbox[0].body.splitlines() if "/accounts/reset/" in line][0].strip()
        path = "/" + link.split("/", 3)[3]
        r = self.client.get(path, follow=True)  # token is swapped into the session, then redirected
        self.assertEqual(r.status_code, 200)
        post_url = r.redirect_chain[-1][0]
        r = self.client.post(post_url, {"new_password1": "Br4nd-New-Passw0rd", "new_password2": "Br4nd-New-Passw0rd"})
        self.assertRedirects(r, reverse("accounts:password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Br4nd-New-Passw0rd"))

    def test_unknown_email_does_not_reveal_or_send(self):
        r = self.client.post(reverse("accounts:password_reset"), {"email": "nobody@example.com"})
        self.assertRedirects(r, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_token_shows_expired_page(self):
        r = self.client.get(reverse("accounts:password_reset_confirm", args=["MQ", "bad-token"]))
        self.assertContains(r, "Link expired")
