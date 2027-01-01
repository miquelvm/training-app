from datetime import date, timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from library.models import StyleTag
from logbook import services
from logbook.models import ClimbAttempt, ExerciseLog, NamedClimb, SessionLog, SetLog
from planning.models import Session
from planning.tests.helpers import (
    create_exercise,
    create_program,
    create_section,
    create_session,
    plan_exercise,
)

from .helpers import entries_of, log_session

HTMX = {"HX-Request": "true"}


class LogbookTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("climber")
        week = create_program(week_counts=[4]).mesocycles.get().weeks.first()
        cls.session = create_session(week, title="Pull day")
        cls.section = create_section(cls.session)
        cls.lift = plan_exercise(cls.section, create_exercise(), 1, sets=2, reps=5, load_kg=60)
        cls.climbing = plan_exercise(
            cls.section, create_exercise("Test climb", "climbing"), 2, grade_min=4, grade_max=5
        )

    def setUp(self):
        self.client.force_login(self.user)

    def url(self, name, *args):
        return reverse(f"logbook:{name}", args=args or [self.session.pk])

    def get(self, name, *args):
        return self.client.get(self.url(name, *args))

    def post(self, name, /, *args, headers=HTMX, **data):
        return self.client.post(self.url(name, *args), data, headers=headers)

    def entry(self, name="Test lift"):
        return entries_of(self.session)[name]

    def post_entry(self, action, name="Test lift", **data):
        return self.post(action, self.session.pk, self.entry(name).key, **data)


class PageTests(LogbookTestCase):
    def test_pages_open_and_need_login(self):
        climb = NamedClimb.objects.create(name="Test arete", grade=4)
        pages = [
            ("session-detail",),
            ("session-log",),
            ("exercise-add",),
            ("climb-add",),
            ("climb-add-new",),
        ]
        urls = [self.url(*page) for page in pages]
        urls += [reverse("logbook:climb-list"), reverse("logbook:climb-new")]
        urls += [climb.get_absolute_url(), reverse("logbook:climb-edit", args=[climb.pk])]
        for url in urls:
            with self.subTest(url):
                self.assertContains(self.client.get(url), 'aria-current="page"', count=1)
        self.client.logout()
        for url in urls:
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 302)

    def test_opening_the_log_writes_nothing(self):
        self.get("session-log")
        self.assertFalse(SessionLog.objects.exists())

    def test_query_counts_stay_constant(self):
        for number in range(2, 5):
            section = create_section(self.session, f"Part {number}", number)
            for position in range(1, 5):
                plan_exercise(section, self.lift.exercise, position, sets=3, reps=5)
                plan_exercise(section, self.climbing.exercise, position + 4, grade_min=3)
        services.log_all_as_planned(self.session)
        for number in range(4):
            climb = NamedClimb(name=f"Test climb {number}", grade=4)
            services.add_climb(self.session, climb)
        # Two of each are the session and user.
        for limit, page in [(11, "session-detail"), (12, "session-log")]:
            with self.subTest(page), self.assertNumQueries(limit):
                self.get(page)
        with self.assertNumQueries(3):
            self.client.get(reverse("logbook:climb-list"))
        with self.assertNumQueries(4):
            self.client.get(climb.get_absolute_url())

    def test_unfinished_log_stays_on_today(self):
        log = log_session(self.session, completed=False)
        day = self.session.date + timedelta(days=60)
        with mock.patch("django.utils.timezone.localdate", return_value=day):
            self.assertContains(self.client.get("/"), "Continue")
            SessionLog.objects.filter(pk=log.pk).update(completed_at="2030-01-08T10:00Z")
            self.assertNotContains(self.client.get("/"), "To log")

    def test_last_load_is_shown_until_the_log_is_finished(self):
        earlier = create_session(date=self.session.date - timedelta(days=2))
        plan_exercise(create_section(earlier), self.lift.exercise, sets=1, reps=5, load_kg=55)
        services.log_all_as_planned(earlier)
        expected = "Last: " + "5 × 55 kg".replace(" ", "\N{NO-BREAK SPACE}")
        for page in ["session-detail", "session-log"]:
            with self.subTest(page):
                self.assertContains(self.get(page), expected)
        log_session(self.session)
        self.assertNotContains(self.get("session-detail"), "Last:")

    def test_results_are_entered_from_a_test_session_that_has_come(self):
        def shows_link(day, **changes):
            Session.objects.filter(pk=self.session.pk).update(**changes)
            with mock.patch("django.utils.timezone.localdate", return_value=day):
                return "Enter results" in self.get("session-detail").content.decode()

        day = self.session.date
        self.assertFalse(shows_link(day))
        self.assertTrue(shows_link(day, kind="test"))
        self.assertFalse(shows_link(day - timedelta(days=1)))
        self.assertFalse(shows_link(day, status="skipped"))

    def test_reusable_sessions_have_no_log(self):
        reusable = create_session(is_reusable=True)
        for page in ["session-detail", "session-log"]:
            self.assertEqual(self.get(page, reusable.pk).status_code, 404)

    def test_skipped_session_says_why_it_cannot_be_logged(self):
        Session.objects.update(status=Session.Status.SKIPPED)
        response = self.client.get(self.url("session-log"), follow=True)
        self.assertContains(response, "Only a planned session can be logged.")
        self.assertNotContains(response, "Log session")


class SavingTests(LogbookTestCase):
    def test_done_returns_the_row(self):
        response = self.post_entry("entry-done", done="yes", keep_closed="on")
        self.assertContains(response, 'value="60"', count=2)
        self.assertNotContains(response, "<html")
        self.assertNotContains(response, " open>")
        self.assertContains(self.post_entry("entry-done", done="yes"), " open>")

    def test_without_htmx_changes_return_to_the_log(self):
        key = self.entry().key
        response = self.post("entry-done", self.session.pk, key, headers=None, done="yes")
        self.assertRedirects(response, self.url("session-log"))

    def test_sets_are_saved_and_kept(self):
        self.post_entry("entry-done", done="yes")
        first, second = SetLog.objects.all()
        data = {f"set-{first.pk}-reps": "4", f"set-{first.pk}-load_kg": "62,5"}
        data |= {f"set-{first.pk}-rpe": ""}
        self.assertEqual(self.post_entry("entry-sets", **data).status_code, 204)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.reps, float(first.load_kg), first.rpe), (4, 62.5, None))
        # The second set was not on the page that was posted.
        self.assertEqual((second.reps, second.load_kg), (5, 60))
        self.assertContains(self.get("session-log"), 'value="62.5"')

    def test_wrong_value_is_named_and_not_saved(self):
        self.post_entry("entry-done", done="yes")
        first = SetLog.objects.first()
        name = f"set-{first.pk}-load_kg"
        for value in ["501", "heavy"]:
            with self.subTest(value):
                response = self.post_entry("entry-sets", **{name: value})
                self.assertContains(response, "Enter 0 to 500 kg.", status_code=422)
                self.assertContains(response, name, status_code=422)
                self.assertEqual(response["HX-Reswap"], "none")
        first.refresh_from_db()
        self.assertEqual(first.load_kg, 60)

    def test_first_tally_marks_the_row_done(self):
        data = {"flashes-4": "2", "sends-4": "", "failed_tries-4": "1"}
        response = self.post_entry("entry-tally", "Test climb", **data)
        self.assertContains(response, "hx-swap-oob")
        tally = self.entry("Test climb").logged_tallies[0]
        self.assertEqual((tally.flashes, tally.sends, tally.failed_tries), (2, 0, 1))
        response = self.post_entry("entry-tally", "Test climb", **(data | {"sends-4": "3"}))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.entry("Test climb").logged_tallies[0].sends, 3)

    def test_only_climbing_has_styles(self):
        self.assertContains(self.get("session-log"), "<legend>Styles</legend>", count=1)

    def test_grade_can_be_added(self):
        response = self.post_entry("grade-add", "Test climb", grade="9")
        self.assertContains(response, 'name="flashes-9"')
        self.assertEqual(self.post_entry("grade-add", "Test climb", grade="18").status_code, 400)

    def test_styles_and_notes(self):
        style = StyleTag.objects.get(name="Roof")
        self.post_entry("entry-details", "Test climb", styles=[style.pk], notes="Good heel hooks")
        page = self.get("session-log")
        self.assertContains(page, "Good heel hooks")
        self.assertEqual(self.entry("Test climb").style_ids, {style.pk})
        self.assertIsNone(self.entry("Test climb").done)

    def test_added_hang_has_a_grip_and_edge(self):
        hang = create_exercise("Test hang", "hang")
        earlier = create_session(date=self.session.date - timedelta(days=2))
        plan = {"sets": 1, "load_kg": 30, "grip": "pinch", "edge_mm": 20}
        plan_exercise(create_section(earlier), hang, **plan)
        services.log_all_as_planned(earlier)
        self.post("exercise-add", headers=None, exercise=hang.pk)
        self.assertContains(self.get("session-log"), 'name="grip"', count=1)

        hold = {"grip": "pinch", "edge_mm": "20"}
        response = self.post_entry("entry-details", "Test hang", **hold, notes="")
        self.assertContains(response, "Pinch · 20 mm")
        self.assertContains(response, "Last:")
        response = self.post_entry("entry-details", "Test hang", **hold, notes="Strong")
        self.assertEqual(response.status_code, 204)
        response = self.post_entry("entry-details", "Test hang", grip="pinch", edge_mm="101")
        self.assertContains(response, "Enter 1 to 100 mm.", status_code=422)
        log = ExerciseLog.objects.get(session_log__session=self.session)
        self.assertEqual((log.grip, log.edge_mm, log.notes), ("pinch", 20, "Strong"))

    def test_planned_exercise_ignores_a_posted_grip(self):
        self.post_entry("entry-details", grip="pinch", edge_mm="20", notes="Easy")
        self.assertEqual(ExerciseLog.objects.get().grip, "")

    def test_session_answers_are_kept_in_a_partial_log(self):
        self.post("log-save", readiness="4", notes="Slept well")
        log = SessionLog.objects.get()
        self.assertEqual((log.readiness, log.rpe, log.notes), (4, None, "Slept well"))
        self.assertContains(self.get("session-log"), "Slept well")
        self.assertContains(self.get("session-detail"), "Continue log")

    def test_body_part_belongs_to_injured(self):
        self.post("log-save", outcome="injured", injury_area="Left elbow")
        self.assertEqual(SessionLog.objects.get().injury_area, "Left elbow")
        self.post("log-save", outcome="ok", injury_area="Left elbow")
        self.assertEqual(SessionLog.objects.get().injury_area, "")

    def test_all_as_planned(self):
        response = self.post("log-as-planned")
        self.assertContains(response, "Test lift")
        self.assertEqual(ExerciseLog.objects.filter(done=True).count(), 2)

    def test_exercise_of_another_session_is_not_found(self):
        other = create_session(date=date(2030, 3, 1))
        planned = plan_exercise(create_section(other), self.lift.exercise)
        response = self.post("entry-done", self.session.pk, f"p{planned.pk}", done="yes")
        self.assertEqual(response.status_code, 404)

    def test_changes_need_post(self):
        self.assertEqual(self.get("log-delete").status_code, 405)
        self.assertEqual(self.get("entry-done", self.session.pk, "p1").status_code, 405)


class FinishTests(LogbookTestCase):
    def test_finish_without_an_outcome_shows_the_error(self):
        response = self.post("session-log", headers=None)
        self.assertContains(response, "Choose an outcome.", status_code=422)
        self.assertContains(response, "autofocus", status_code=422)

    def test_plan_and_actual_are_shown_together(self):
        self.post("log-as-planned")
        SetLog.objects.filter(number=2).update(reps=3)
        self.post("log-save", outcome="great", rpe="8")
        self.assertRedirects(self.post("session-log", headers=None), self.url("session-detail"))
        page = self.get("session-detail")
        self.assertContains(page, SetLog(reps=5, load_kg=60).summary, count=3)
        self.assertContains(page, SetLog(reps=3, load_kg=60).summary, count=1)
        self.assertContains(page, "Reopen log")
        self.assertRedirects(self.get("session-log"), self.url("session-detail"))

    def test_not_done_values_are_not_shown_as_actual(self):
        self.post_entry("entry-done", done="yes")
        self.post_entry("entry-done", done="no")
        self.assertEqual({actual for _, _, actual in self.entry().comparison}, {""})

    def test_reopen_keeps_the_answers(self):
        log_session(self.session)
        self.assertRedirects(self.post("log-reopen", headers=None), self.url("session-log"))
        log = SessionLog.objects.get()
        self.assertEqual((log.outcome, log.completed_at), ("ok", None))

    def test_change_to_a_completed_log_is_refused(self):
        log_session(self.session)
        response = self.post_entry("entry-done", done="yes")
        self.assertContains(response, "Reopen the log first.", status_code=422)
        self.assertEqual(self.post("log-save", outcome="bad").status_code, 422)
        self.assertEqual(SessionLog.objects.get().outcome, "ok")

    def test_delete_log(self):
        log_session(self.session)
        self.post("log-delete", headers=None)
        self.assertFalse(SessionLog.objects.exists())


class LockedPlanTests(LogbookTestCase):
    def plan_urls(self):
        section, planned, session = self.section.pk, self.lift.pk, self.session.pk
        return [
            reverse(f"planning:{name}", args=args)
            for name, *args in [
                ("session-edit", session),
                ("session-details", session),
                ("section-new", session),
                ("section-edit", section),
                ("section-delete", section),
                ("section-move", section),
                ("exercise-pick", section),
                ("planned-new", section, self.lift.exercise_id),
                ("planned-edit", planned),
                ("planned-delete", planned),
                ("planned-move", planned),
            ]
        ]

    def test_completed_plan_is_read_only_until_reopened(self):
        log_session(self.session)
        data = {"title": "Changed", "kind": "mixed", "name": "Changed", "rounds": 2, "step": 1}
        for url in self.plan_urls():
            with self.subTest(url):
                response = self.client.post(url, data)
                # session-edit and exercise-pick only accept GET.
                if response.status_code == 405:
                    response = self.client.get(url)
                self.assertRedirects(response, self.url("session-detail"))
        self.lift.refresh_from_db()
        self.section.refresh_from_db()
        self.session.refresh_from_db()
        self.assertEqual(self.section.name, "Main")
        self.assertEqual(self.session.title, "Pull day")
        self.assertEqual((self.lift.sets, self.lift.position), (2, 1))
        self.assertEqual(self.session.sections.count(), 1)

        services.reopen(self.session)
        for url in self.plan_urls():
            if not url.endswith(("/move/", "/delete/")):
                with self.subTest(url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_reordering_with_htmx_opens_the_session(self):
        log_session(self.session)
        url = reverse("planning:planned-move", args=[self.lift.pk])
        response = self.client.post(url, {"step": 1}, headers=HTMX)
        self.assertEqual(response["HX-Redirect"], self.url("session-detail"))

    def test_plan_pages_say_what_blocks_them(self):
        log_session(self.session, completed=False)
        program = self.session.week.mesocycle.program
        message = "Block 1, Week 1 has a logged session."
        for name, pk in [
            ("program-delete", program.pk),
            ("mesocycle-delete", self.session.week.mesocycle_id),
            ("week-remove", self.session.week_id),
        ]:
            with self.subTest(name):
                response = self.client.post(reverse(f"planning:{name}", args=[pk]), follow=True)
                self.assertContains(response, message)
        data = {"name": "Test cycle", "start_date": program.start_date + timedelta(days=7)}
        response = self.client.post(reverse("planning:program-edit", args=[program.pk]), data)
        self.assertContains(response, message)
        for name in ["session-delete", "session-skip", "session-replace"]:
            url = reverse(f"planning:{name}", args=[self.session.pk])
            with self.subTest(name):
                self.assertContains(self.client.post(url, follow=True), "Delete the log first.")

    def test_logged_outdoor_session_cannot_be_undone(self):
        url = reverse("planning:session-replace", args=[self.session.pk])
        self.client.post(url)
        log_session(Session.objects.get(kind="outdoor"))
        url = reverse("planning:session-undo-replace", args=[self.session.pk])
        self.assertContains(self.client.post(url, follow=True), "Delete the log of the outdoor")
        self.assertEqual(Session.objects.count(), 2)


class AddedExerciseTests(LogbookTestCase):
    def test_add_and_remove(self):
        exercise = create_exercise("Test dip")
        response = self.post("exercise-add", headers=None, exercise=exercise.pk)
        entry = self.entry("Test dip")
        self.assertRedirects(response, f"{self.url('session-log')}#entry-{entry.key}")
        self.assertContains(self.get("session-log"), "Added")
        self.post("entry-remove", self.session.pk, entry.key, headers=None)
        self.assertNotIn("Test dip", entries_of(self.session))

    def test_exercise_only_in_a_log_counts_as_used(self):
        exercise = create_exercise("Test dip")
        self.post("exercise-add", headers=None, exercise=exercise.pk)
        self.assertTrue(exercise.is_used)
        url = reverse("library:exercise-delete", args=[exercise.pk])
        self.assertContains(self.client.post(url, follow=True), "Already used.")


class ClimbTests(LogbookTestCase):
    def add_climb(self):
        data = {"name": "Test arete", "kind": "moonboard_40", "grade": "6"}
        response = self.post("climb-add-new", headers=None, **data)
        self.assertRedirects(response, f"{self.url('session-log')}#climbs")
        return NamedClimb.objects.get()

    def test_new_climb_is_logged_and_followed(self):
        climb = self.add_climb()
        attempt = ClimbAttempt.objects.get()
        self.post("attempt-save", self.session.pk, attempt.pk, tries="4", sent="on")
        page = self.client.get(climb.get_absolute_url())
        self.assertContains(page, "7 Jan 2030")
        self.assertContains(page, "Sent, 4 tries")

    def test_existing_climb_is_offered_once(self):
        climb = NamedClimb.objects.create(name="Test slab", grade=3)
        self.assertContains(self.get("climb-add"), "Test slab")
        self.post("climb-add", headers=None, climb=climb.pk)
        self.assertNotContains(self.get("climb-add"), "Test slab")

    def test_only_outdoor_climbs_have_a_place(self):
        data = {"name": "Test arete", "grade": "10", "place": "Test crag"}
        url = reverse("logbook:climb-new")
        for kind, place in [("outdoors", "Test crag"), ("spraywall", "")]:
            with self.subTest(kind):
                self.client.post(url, data | {"kind": kind})
                self.assertEqual(NamedClimb.objects.get(kind=kind).place, place)

    def test_climbs_are_graded_up_to_v10(self):
        data = {"name": "Test arete", "kind": "gym", "grade": "11"}
        response = self.client.post(reverse("logbook:climb-new"), data)
        self.assertContains(response, "V10</option>")
        self.assertNotContains(response, "V11</option>")
        self.assertFalse(NamedClimb.objects.exists())

    def test_tries_need_a_number(self):
        self.add_climb()
        attempt = ClimbAttempt.objects.get()
        for value in ["", "0"]:
            response = self.post("attempt-save", self.session.pk, attempt.pk, tries=value)
            self.assertContains(response, "Enter 1 to 999.", status_code=422)

    def test_climb_in_a_log_cannot_be_deleted(self):
        climb = self.add_climb()
        url = reverse("logbook:climb-delete", args=[climb.pk])
        self.assertContains(self.client.post(url, follow=True), "Used in a log.")
        self.post("attempt-remove", self.session.pk, ClimbAttempt.objects.get().pk, headers=None)
        self.client.post(url)
        self.assertFalse(NamedClimb.objects.exists())


class OutcomeTests(LogbookTestCase):
    def get_today(self):
        with mock.patch("planning.views.timezone.localdate", return_value=self.session.date):
            return self.client.get(reverse("planning:today"))

    def test_today_offers_the_log_until_it_is_complete(self):
        self.assertContains(self.get_today(), self.url("session-log"))
        log = log_session(self.session, completed=False)
        self.assertContains(self.get_today(), "Unfinished")
        self.assertContains(self.get_today(), "Continue")
        SessionLog.objects.filter(pk=log.pk).update(completed_at="2030-01-07T20:00Z")
        self.assertNotContains(self.get_today(), self.url("session-log"))
        self.assertContains(self.get_today(), "Mixed, OK")

    def test_calendar_and_plan_show_the_outcome(self):
        log_session(self.session)
        month = self.client.get(reverse("planning:calendar-month") + "?month=2030-01")
        self.assertContains(month, "Mixed, OK")
        for url in [
            reverse("planning:calendar") + "?week=2030-01-07",
            reverse("planning:week-detail", args=[self.session.week_id]),
        ]:
            page = self.client.get(url)
            self.assertContains(page, "badge--ok")
            self.assertContains(page, self.url("session-detail"))
