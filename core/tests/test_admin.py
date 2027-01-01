from datetime import date

from django.apps import apps
from django.contrib import admin
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import AppState
from library.models import StyleTag
from logbook.models import NamedClimb, SessionLog
from planning.models import Session
from planning.tests.helpers import create_program, create_section, create_session, plan_exercise
from progress.tests.helpers import add_result, create_test, log_exercise

OWN_APPS = ["core", "library", "planning", "logbook", "progress"]
OWN_MODELS = [model for app in OWN_APPS for model in apps.get_app_config(app).get_models()]


def admin_url(model, page, *args):
    return reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_{page}", args=args)


class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser("climber", password="invented-pass-1")
        week = create_program(week_counts=[1]).mesocycles.get().weeks.get()
        session = create_session(week)
        exercise = log_exercise().exercise
        planned = plan_exercise(create_section(session), exercise, sets=3, reps=5, load_kg=20)
        entry = log_exercise(planned=planned)
        entry.sets.create(number=1, reps=5, load_kg=20)
        entry.tallies.create(grade=3, sends=1)
        entry.styles.add(StyleTag.objects.first())
        climb = NamedClimb.objects.create(name="Test climb", grade=4)
        climb.attempts.create(session_log=entry.session_log, tries=2, sent=True)
        add_result(create_test(), 50)
        AppState.objects.create(pk=1)

    def setUp(self):
        self.client.force_login(self.user)

    def test_every_model_is_registered(self):
        self.assertEqual([m for m in OWN_MODELS if not admin.site.is_registered(m)], [])

    def test_every_list_search_and_change_page_opens(self):
        for model in OWN_MODELS:
            with self.subTest(model.__name__):
                item = model.objects.first()
                self.assertIsNotNone(item)
                changelist = admin_url(model, "changelist")
                self.assertContains(self.client.get(changelist), 'id="result_list"')
                self.assertEqual(self.client.get(changelist, {"q": "test"}).status_code, 200)
                change = self.client.get(admin_url(model, "change", item.pk))
                self.assertEqual(change.status_code, 200)

    def test_every_add_page_opens_except_app_state(self):
        for model in OWN_MODELS:
            with self.subTest(model.__name__):
                expected = 403 if model is AppState else 200
                response = self.client.get(admin_url(model, "add"))
                self.assertEqual(response.status_code, expected)

    def test_change_is_saved(self):
        climb = NamedClimb.objects.get()
        data = {"name": "Renamed", "kind": "gym", "grade": 5}
        url = admin_url(NamedClimb, "change", climb.pk)
        self.assertRedirects(self.client.post(url, data), admin_url(NamedClimb, "changelist"))
        climb.refresh_from_db()
        self.assertEqual((climb.name, climb.grade), ("Renamed", 5))

    def test_broken_constraint_shows_an_error(self):
        session = create_session(date=date(2030, 1, 7))
        data = {
            "title": "No date",
            "kind": "mixed",
            "status": "planned",
            "position": 1,
            "sections-TOTAL_FORMS": 0,
            "sections-INITIAL_FORMS": 0,
        }
        response = self.client.post(admin_url(Session, "change", session.pk), data)
        self.assertContains(response, "session_reusable_or_dated")

    def test_logged_session_cannot_be_deleted(self):
        session = SessionLog.objects.first().session
        self.client.post(admin_url(Session, "delete", session.pk), {"post": "yes"})
        self.assertTrue(Session.objects.filter(pk=session.pk).exists())

    def test_signed_out_visitor_is_sent_to_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
