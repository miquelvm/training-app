from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

PAGES = {
    "planning:today": "Today",
    "planning:calendar": "Calendar",
    "planning:plan": "Plan",
    "progress:index": "Progress",
    "core:more": "More",
    "core:settings": "More",
}


class SignedOutTests(TestCase):
    def test_every_page_redirects_to_login(self):
        for name in PAGES:
            with self.subTest(name):
                url = reverse(name)
                self.assertRedirects(self.client.get(url), f"{reverse('core:login')}?next={url}")

    def test_login_page_opens(self):
        self.assertContains(self.client.get(reverse("core:login")), "Log in")


class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("climber", password="invented-pass-1")

    def log_in(self, password="invented-pass-1", **extra):
        data = {"username": "climber", "password": password} | extra
        return self.client.post(reverse("core:login"), data)

    def test_login_opens_today_and_lasts_90_days(self):
        self.assertRedirects(self.log_in(), reverse("planning:today"))
        remaining = self.client.session.get_expiry_date() - timezone.now()
        self.assertAlmostEqual(remaining, timedelta(days=90), delta=timedelta(minutes=1))

    def test_login_returns_to_requested_page(self):
        self.assertRedirects(self.log_in(next="/plan/"), "/plan/")

    def test_login_ignores_external_next(self):
        self.assertRedirects(self.log_in(next="https://example.com/"), reverse("planning:today"))

    def test_wrong_password_shows_error(self):
        response = self.log_in(password="wrong")
        self.assertContains(response, "Wrong username or password.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("core:logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("core:logout")), reverse("core:login"))
        self.assertNotIn("_auth_user_id", self.client.session)


class NavigationTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("climber"))

    def test_pages_open_and_mark_one_current_item(self):
        for name, label in PAGES.items():
            with self.subTest(name):
                # Session and user only.
                with self.assertNumQueries(2):
                    response = self.client.get(reverse(name))
                self.assertContains(response, 'aria-current="page"', count=1)
                current = response.content.decode().split('aria-current="page"')[1]
                self.assertIn(label, current.split("</a>")[0])

    def test_unknown_page_uses_own_error_page(self):
        response = self.client.get("/nothing-here/")
        self.assertContains(response, "Page not found", status_code=404)
