from datetime import date, datetime, time, timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import AppState
from library.models import Exercise
from planning import services
from planning.models import KIND_FIELDS, Mesocycle, PlannedExercise, Program, Section, Session, Week

from .helpers import (
    MONDAY,
    create_exercise,
    create_program,
    create_section,
    create_session,
    plan_exercise,
)


def on_day(day):
    return mock.patch("planning.views.timezone.localdate", return_value=day)


class PlanningTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("climber")
        cls.program = create_program(week_counts=[8])
        cls.week = cls.program.mesocycles.get().weeks.first()
        cls.session = create_session(cls.week, title="Finger day", is_high=True)
        cls.section = create_section(cls.session)
        cls.exercise = create_exercise()
        cls.planned = plan_exercise(cls.section, cls.exercise, sets=3, reps=5)

    def setUp(self):
        self.client.force_login(self.user)

    def url(self, name, *args):
        return reverse(f"planning:{name}", args=args)

    def get(self, name, *args):
        return self.client.get(self.url(name, *args))

    def post(self, name, /, *args, **data):
        return self.client.post(self.url(name, *args), data)


class PageTests(PlanningTestCase):
    def test_every_page_opens_and_needs_login(self):
        pages = [
            ("today",),
            ("calendar",),
            ("calendar-month",),
            ("session-add",),
            ("session-move", self.session.pk),
            ("plan",),
            ("program-new",),
            ("reusable-list",),
            ("program-detail", self.program.pk),
            ("program-edit", self.program.pk),
            ("program-repeat", self.program.pk),
            ("mesocycle-new", self.program.pk),
            ("mesocycle-repeat", self.week.mesocycle_id),
            ("mesocycle-edit", self.week.mesocycle_id),
            ("week-detail", self.week.pk),
            ("week-edit", self.week.pk),
            ("week-fill", self.week.pk),
            ("session-new", self.week.pk),
            ("session-use", self.week.pk),
            ("session-edit", self.session.pk),
            ("session-details", self.session.pk),
            ("session-duplicate", self.session.pk),
            ("section-new", self.session.pk),
            ("section-edit", self.section.pk),
            ("exercise-pick", self.section.pk),
            ("planned-new", self.section.pk, self.exercise.pk),
            ("planned-edit", self.planned.pk),
        ]
        for page in pages:
            with self.subTest(page[0]):
                self.assertContains(self.get(*page), 'aria-current="page"', count=1)
        self.client.logout()
        for page in pages:
            with self.subTest(page[0]):
                self.assertEqual(self.get(*page).status_code, 302)

    def test_changes_need_post(self):
        for name, pk in [
            ("program-delete", self.program.pk),
            ("mesocycle-delete", self.week.mesocycle_id),
            ("week-add-after", self.week.pk),
            ("week-remove", self.week.pk),
            ("session-save-reusable", self.session.pk),
            ("session-skip", self.session.pk),
            ("session-undo-skip", self.session.pk),
            ("session-replace", self.session.pk),
            ("session-undo-replace", self.session.pk),
            ("session-delete", self.session.pk),
            ("section-delete", self.section.pk),
            ("section-move", self.section.pk),
            ("planned-delete", self.planned.pk),
            ("planned-move", self.planned.pk),
        ]:
            with self.subTest(name):
                self.assertEqual(self.get(name, pk).status_code, 405)

    def test_query_counts_stay_constant(self):
        for number in range(2, 5):
            services.add_mesocycle(Mesocycle(program=self.program, name=f"Block {number}"), 6)
        services.fill_weeks(self.week, self.week.mesocycle.weeks.exclude(pk=self.week.pk))
        for number in range(2, 6):
            section = create_section(self.session, f"Part {number}", number)
            for position in range(1, 6):
                plan_exercise(section, self.exercise, position)
            create_session(self.week, day=number)
        # Two of each are the session and user.
        for limit, page in [
            (7, ("plan",)),
            (6, ("program-detail", self.program.pk)),
            (6, ("week-detail", self.week.pk)),
            (6, ("session-edit", self.session.pk)),
        ]:
            with self.subTest(page[0]), self.assertNumQueries(limit):
                self.get(*page)
        for limit, name in [(6, "today"), (4, "calendar"), (3, "calendar-month")]:
            with self.subTest(name), on_day(self.week.start_date), self.assertNumQueries(limit):
                self.get(name)


class ProgramViewTests(PlanningTestCase):
    def test_28_week_program_can_be_created(self):
        start = MONDAY + timedelta(weeks=8)
        self.post("program-new", name="Long cycle", start_date=start)
        program = Program.objects.get(name="Long cycle")
        for name, week_count in [("A", 8), ("B", 8), ("C", 6), ("D", 6)]:
            self.post("mesocycle-new", program.pk, name=name, week_count=week_count)
        response = self.get("program-detail", program.pk)
        self.assertContains(response, "28 weeks")
        self.assertEqual(program.mesocycles.count(), 4)

    def test_start_must_be_a_monday(self):
        response = self.post("program-new", name="Bad", start_date=MONDAY + timedelta(days=1))
        self.assertFormError(response.context["form"], "start_date", "Choose a Monday.")

    def test_overlap_is_shown_beside_the_field(self):
        response = self.post("program-new", name="Bad", start_date=MONDAY)
        form = response.context["form"]
        self.assertFormError(form, "start_date", "Overlaps with Test cycle.")
        self.assertIn("autofocus", form.fields["start_date"].widget.attrs)
        self.assertFalse(Program.objects.filter(name="Bad").exists())

    def test_program_with_used_exercises_can_be_deleted(self):
        self.assertRedirects(self.post("program-delete", self.program.pk), self.url("plan"))
        self.assertFalse(Session.objects.exists())
        self.assertTrue(Exercise.objects.filter(pk=self.exercise.pk).exists())


class RepeatViewTests(PlanningTestCase):
    def test_program_is_repeated_after_the_last_one(self):
        with on_day(MONDAY):
            form = self.get("program-repeat", self.program.pk).context["form"]
        start = MONDAY + timedelta(weeks=8)
        self.assertEqual(form.initial, {"name": "Test cycle", "start_date": start})
        response = self.post("program-repeat", self.program.pk, name="Second", start_date=start)
        copy = Program.objects.get(name="Second")
        self.assertRedirects(response, self.url("program-detail", copy.pk))
        self.assertEqual(services.program_weeks(copy).count(), 8)

    def test_start_must_be_a_free_monday(self):
        for days, message in [(57, "Choose a Monday."), (7, "Overlaps with Test cycle.")]:
            with self.subTest(message):
                start = MONDAY + timedelta(days=days)
                response = self.post("program-repeat", self.program.pk, name="X", start_date=start)
                self.assertFormError(response.context["form"], "start_date", message)
        self.assertEqual(Program.objects.count(), 1)

    def test_mesocycle_is_repeated_with_its_name(self):
        pk = self.week.mesocycle_id
        self.assertEqual(
            self.get("mesocycle-repeat", pk).context["form"].initial["name"], "Block 1"
        )
        response = self.post("mesocycle-repeat", pk, name="Block 1")
        self.assertRedirects(response, self.url("program-detail", self.program.pk))
        self.assertEqual(self.program.mesocycles.filter(name="Block 1").count(), 2)

    def test_mesocycle_overlap_is_shown_beside_the_name(self):
        create_program("Next", MONDAY + timedelta(weeks=8), week_counts=[1])
        response = self.post("mesocycle-repeat", self.week.mesocycle_id, name="Block 1")
        self.assertFormError(response.context["form"], "name", "Overlaps with Next.")
        self.assertEqual(self.program.mesocycles.count(), 1)


class WeekViewTests(PlanningTestCase):
    def test_label_and_deload_show(self):
        self.post("week-edit", self.week.pk, label="Tests", is_deload="on")
        response = self.get("week-detail", self.week.pk)
        self.assertContains(response, "Tests")
        self.assertContains(response, "Deload")

    def test_high_mark_shows(self):
        self.assertContains(self.get("week-detail", self.week.pk), "High")
        self.assertContains(self.get("session-edit", self.session.pk), "High")

    def test_eight_week_mesocycle_is_filled_in_one_action(self):
        weeks = self.week.mesocycle.weeks
        form = self.get("week-fill", self.week.pk).context["form"]
        self.assertEqual(len(form.initial.get("weeks", form.fields["weeks"].initial)), 7)
        self.post("week-fill", self.week.pk, weeks=[week.pk for week in weeks.all()[1:]])
        self.assertEqual([week.sessions.count() for week in weeks.all()], [1] * 8)

    def test_fill_offers_empty_weeks_and_leaves_deload_unticked(self):
        second, third, *_, last = self.week.mesocycle.weeks.all()[1:]
        create_session(second)
        Week.objects.filter(pk=last.pk).update(is_deload=True)
        field = self.get("week-fill", self.week.pk).context["form"].fields["weeks"]
        self.assertNotIn(second, field.queryset)
        self.assertIn(last, field.queryset)
        self.assertIn(third, field.initial)
        self.assertNotIn(last, field.initial)
        response = self.post("week-fill", self.week.pk, weeks=[second.pk])
        self.assertTrue(response.context["form"].errors)

    def test_only_week_is_kept_with_a_message(self):
        other = create_program("Other", MONDAY + timedelta(weeks=20), [1])
        week = other.mesocycles.get().weeks.get()
        url = self.url("week-remove", week.pk)
        self.assertContains(self.client.post(url, follow=True), "Delete the mesocycle instead.")

    def test_added_week_is_listed_by_date(self):
        self.post("week-add-after", self.week.pk)
        mesocycle = self.get("plan").context["mesocycles"][0]
        self.assertEqual([week.position for week in mesocycle.weeks.all()], list(range(1, 10)))
        field = self.get("week-fill", self.week.pk).context["form"].fields["weeks"]
        self.assertEqual([week.position for week in field.queryset], list(range(2, 10)))


class SessionViewTests(PlanningTestCase):
    def test_create_opens_the_editor(self):
        day = self.week.days[4]
        data = {"title": "New one", "kind": "strength", "day": day.isoformat()}
        response = self.post("session-new", self.week.pk, **data)
        session = Session.objects.get(title="New one")
        self.assertRedirects(response, self.url("session-edit", session.pk))
        self.assertEqual((session.week, session.date), (self.week, day))

    def test_first_free_day_is_suggested(self):
        form = self.get("session-new", self.week.pk).context["form"]
        self.assertEqual(form.fields["day"].initial, self.week.days[1].isoformat())

    def test_day_outside_the_week_is_refused(self):
        day = self.week.start_date + timedelta(days=7)
        data = {"title": "New one", "kind": "strength", "day": day.isoformat()}
        self.assertIn("day", self.post("session-new", self.week.pk, **data).context["form"].errors)

    def test_editing_a_moved_session_keeps_its_date(self):
        day = self.week.start_date + timedelta(days=9)
        services.move_session(self.session, day)
        self.post("session-details", self.session.pk, title="Renamed", kind="fingers")
        self.session.refresh_from_db()
        self.assertEqual((self.session.title, self.session.date), ("Renamed", day))

    def test_duplicate_joins_the_week_of_its_date(self):
        day = self.week.start_date + timedelta(days=16)
        self.post("session-duplicate", self.session.pk, date=day)
        copy = Session.objects.get(date=day)
        self.assertEqual(copy.week.position, 3)
        self.assertEqual(copy.sections.get().exercises.count(), 1)

    def test_duplicate_outside_the_program_is_refused(self):
        for day in (MONDAY - timedelta(days=1), MONDAY + timedelta(weeks=8)):
            with self.subTest(day):
                response = self.post("session-duplicate", self.session.pk, date=day)
                self.assertFormError(
                    response.context["form"], "date", "Choose a date in this program."
                )

    def test_save_as_reusable_then_use(self):
        self.post("session-save-reusable", self.session.pk)
        reusable = Session.objects.get(is_reusable=True)
        self.assertContains(self.get("reusable-list"), "Finger day")
        for name in ("session-edit", "session-details"):
            self.assertEqual(self.get(name, reusable.pk).status_code, 200)

        day = self.week.days[5]
        self.post("session-use", self.week.pk, session=reusable.pk, day=day.isoformat())
        self.assertEqual(Session.objects.get(date=day).title, "Finger day")

        self.post("session-details", reusable.pk, title="Changed", kind="mixed")
        self.assertEqual(Session.objects.filter(title="Changed").count(), 1)
        self.assertRedirects(self.post("session-delete", reusable.pk), self.url("reusable-list"))

    def test_planned_session_cannot_be_used_as_reusable(self):
        data = {"session": self.session.pk, "day": self.week.days[5].isoformat()}
        self.assertIn(
            "session", self.post("session-use", self.week.pk, **data).context["form"].errors
        )


class PlannedExerciseViewTests(PlanningTestCase):
    def test_each_type_shows_only_its_fields(self):
        for kind, names in KIND_FIELDS.items():
            for per_hand in (False, True):
                if kind == "climbing" and per_hand:
                    continue
                exercise = create_exercise(f"{kind} {per_hand}", kind, per_hand=per_hand)
                expected = {*names, "target_note", "notes"}
                if not per_hand:
                    expected.discard("load_left_kg")
                with self.subTest(kind=kind, per_hand=per_hand):
                    form = self.get("planned-new", self.section.pk, exercise.pk).context["form"]
                    self.assertEqual(set(form.fields), expected)

    def test_fields_of_other_types_are_ignored(self):
        exercise = create_exercise("Test plank", "timed")
        self.post("planned-new", self.section.pk, exercise.pk, sets=2, work_s=40, reps=9, load_kg=5)
        planned = PlannedExercise.objects.get(exercise=exercise)
        self.assertEqual((planned.sets, planned.work_s, planned.position), (2, 40, 2))
        self.assertEqual((planned.reps, planned.load_kg), (None, None))

    def test_out_of_range_says_what_to_enter(self):
        response = self.post("planned-edit", self.planned.pk, load_kg=501, target_rpe=0)
        form = response.context["form"]
        self.assertFormError(form, "load_kg", "Enter 0 to 500 kg.")
        self.assertFormError(form, "target_rpe", "Enter 1 to 10.")

    def test_grades_need_an_order(self):
        climb = create_exercise("Test climb", "climbing")
        response = self.post("planned-new", self.section.pk, climb.pk, grade_min=5, grade_max=3)
        self.assertFormError(
            response.context["form"], "grade_max", "Choose the lowest grade or higher."
        )

    def test_v0_is_kept(self):
        climb = create_exercise("Test climb", "climbing")
        self.post("planned-new", self.section.pk, climb.pk, grade_min=0, grade_max=0)
        self.assertEqual(PlannedExercise.objects.get(exercise=climb).summary, "V0")

    def test_left_load_needs_the_other_load(self):
        lift = create_exercise("Test one-arm", per_hand=True)
        response = self.post("planned-new", self.section.pk, lift.pk, load_left_kg=10)
        self.assertFormError(response.context["form"], "load_kg", "Enter this load too.")
        self.post("planned-new", self.section.pk, lift.pk, load_kg="12.5", load_left_kg=10)
        self.assertEqual(PlannedExercise.objects.get(exercise=lift).load_kg, Decimal("12.50"))

    def test_archived_exercise_stays_planned_but_is_not_offered(self):
        Exercise.objects.filter(pk=self.exercise.pk).update(is_archived=True)
        self.assertNotContains(self.get("exercise-pick", self.section.pk), "Test lift")
        response = self.get("planned-new", self.section.pk, self.exercise.pk)
        self.assertEqual(response.status_code, 404)
        self.assertContains(self.get("session-edit", self.session.pk), "Test lift")
        self.assertEqual(self.get("planned-edit", self.planned.pk).status_code, 200)

    def test_move_returns_the_sections_for_htmx_and_redirects_without(self):
        section = Section.objects.create(session=self.session, name="Last", position=2)
        url = self.url("section-move", section.pk)
        response = self.client.post(url, {"step": "-1"}, headers={"HX-Request": "true"})
        self.assertTemplateUsed(response, "planning/_sections.html")
        self.assertTemplateNotUsed(response, "base.html")
        self.assertEqual(self.session.sections.first(), section)
        editor = self.url("session-edit", self.session.pk)
        self.assertRedirects(self.client.post(url, {"step": "1"}), editor)
        self.assertEqual(self.post("planned-move", self.planned.pk, step="5").status_code, 400)


class LaterWeeksViewTests(PlanningTestCase):
    LABEL = "Also in later weeks"

    def copy_week(self):
        services.fill_weeks(self.week, self.week.mesocycle.weeks.filter(position__in=[2, 3]))

    def test_option_shows_only_with_a_later_session(self):
        pages = [("planned-edit", self.planned.pk)]
        pages += [("planned-new", self.section.pk, self.exercise.pk)]
        for page in pages:
            self.assertNotContains(self.get(*page), self.LABEL)
        self.copy_week()
        # Once to save and once to remove.
        for page, count in zip(pages, [2, 1], strict=True):
            self.assertContains(self.get(*page), self.LABEL, count=count)

    def test_edit_add_and_remove_say_which_weeks_changed(self):
        self.copy_week()
        data = {"sets": 4, "reps": 5, "in_later_weeks": "on"}
        edit = self.url("planned-edit", self.planned.pk)
        response = self.client.post(edit, data, follow=True)
        self.assertContains(response, "Exercise saved. Also in Week 2, Week 3.")
        response = self.client.post(edit, data, follow=True)
        self.assertContains(response, "No later week changed.")

        press = create_exercise("Test press")
        new = self.url("planned-new", self.section.pk, press.pk)
        response = self.client.post(new, data, follow=True)
        self.assertContains(response, "Exercise added. Also in Week 2, Week 3.")
        self.assertEqual(press.planned_exercises.count(), 3)

        remove = self.url("planned-delete", self.planned.pk)
        response = self.client.post(remove, {"in_later_weeks": "on"}, follow=True)
        self.assertContains(response, "Exercise removed. Also in Week 2, Week 3.")
        self.assertFalse(self.exercise.planned_exercises.exists())

    def test_unticked_changes_only_this_week(self):
        self.copy_week()
        self.post("planned-edit", self.planned.pk, sets=4)
        self.post("planned-delete", self.planned.pk)
        self.assertEqual(list(PlannedExercise.objects.values_list("sets", flat=True)), [3, 3])


class UsedExerciseTests(PlanningTestCase):
    def test_used_exercise_can_be_archived_but_not_deleted(self):
        url = reverse("library:exercise-delete", args=[self.exercise.pk])
        self.assertContains(self.client.post(url, follow=True), "Already used.")
        self.client.post(reverse("library:exercise-archive", args=[self.exercise.pk]))
        self.exercise.refresh_from_db()
        self.assertTrue(self.exercise.is_archived)

    def test_type_is_locked_once_used(self):
        url = reverse("library:exercise-edit", args=[self.exercise.pk])
        data = {"name": "Renamed", "kind": "timed", "category": "pull"}
        self.assertNotContains(self.client.get(url), "delete-dialog")
        self.client.post(url, data)
        self.exercise.refresh_from_db()
        self.assertEqual((self.exercise.name, self.exercise.kind), ("Renamed", "strength"))

        self.planned.delete()
        self.client.post(url, data)
        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.kind, "timed")


class TodayTests(PlanningTestCase):
    def test_training_day(self):
        with on_day(self.session.date):
            response = self.get("today")
        self.assertEqual(response.context["sessions"], [self.session])
        self.assertContains(response, "Finger day")
        self.assertContains(response, "Week 1 of 8")
        self.assertNotContains(response, "No session today.")

    def test_rest_day(self):
        with on_day(self.week.days[1]):
            response = self.get("today")
        self.assertContains(response, "No session today.")
        self.assertContains(response, "Week 1 of 8")
        self.assertEqual(response.context["sessions"], [])

    def test_outside_a_program(self):
        day = MONDAY - timedelta(days=3)
        one_off = create_session(date=day, title="Extra")
        with on_day(day):
            response = self.get("today")
        self.assertEqual(response.context["sessions"], [one_off])
        self.assertIsNone(response.context["week"])
        self.assertNotContains(response, "Block 1")

    def test_reusable_sessions_are_not_shown(self):
        services.save_as_reusable(self.session)
        with on_day(self.session.date):
            self.assertEqual(self.get("today").context["sessions"], [self.session])

    def test_unlogged_session_is_listed_for_a_week(self):
        day = self.session.date
        for days, expected in [(0, []), (1, [self.session]), (7, [self.session]), (8, [])]:
            with self.subTest(days), on_day(day + timedelta(days=days)):
                self.assertEqual(list(self.get("today").context["earlier"]), expected)
        with on_day(day + timedelta(days=1)):
            self.assertContains(self.get("today"), "To log")
            self.assertContains(
                self.get("today"), reverse("logbook:session-log", args=[self.session.pk])
            )

    def test_only_sessions_that_can_be_logged_are_listed(self):
        day = self.session.date + timedelta(days=1)
        services.save_as_reusable(self.session)
        for status in (Session.Status.SKIPPED, Session.Status.REPLACED):
            Session.objects.filter(pk=self.session.pk).update(status=status)
            with self.subTest(status), on_day(day):
                response = self.get("today")
                self.assertFalse(response.context["earlier"])
                self.assertNotContains(response, "To log")

    def test_download_reminder_appears_after_30_days(self):
        with on_day(MONDAY):
            self.assertContains(self.get("today"), "No download yet")
        downloaded_at = timezone.make_aware(datetime.combine(MONDAY, time(23, 30)))
        AppState.objects.create(last_download_at=downloaded_at)
        with on_day(MONDAY + timedelta(days=30)):
            self.assertNotContains(self.get("today"), "download")
        with on_day(MONDAY + timedelta(days=31)):
            self.assertContains(self.get("today"), "Last download 31 days ago")


class CalendarTests(PlanningTestCase):
    def get_page(self, name, **query):
        return self.client.get(self.url(name), query)

    def test_any_day_opens_its_week(self):
        response = self.get_page("calendar", week=self.week.days[3])
        days = response.context["days"]
        self.assertEqual([day for day, _ in days], self.week.days)
        self.assertEqual(days[0][1], [self.session])
        self.assertContains(response, "Week 1 of 8")

    def test_moved_session_shows_on_its_new_date(self):
        day = self.week.start_date + timedelta(days=8)
        services.move_session(self.session, day)
        self.assertNotContains(self.get_page("calendar", week=MONDAY), "Finger day")
        self.assertContains(self.get_page("calendar", week=day), "Finger day")

    def test_month_has_whole_weeks(self):
        for month, start, week_count in [
            ("2030-01", date(2029, 12, 31), 5),
            ("2027-02", date(2027, 2, 1), 4),
            ("2030-12", date(2030, 11, 25), 6),
        ]:
            with self.subTest(month):
                weeks = self.get_page("calendar-month", month=month).context["weeks"]
                self.assertEqual(weeks[0][0][0], start)
                self.assertEqual([len(week) for week in weeks], [7] * week_count)

    def test_month_links_cross_the_year(self):
        response = self.get_page("calendar-month", month="2030-12")
        self.assertContains(response, "?month=2030-11")
        self.assertContains(response, "?month=2031-01")

    def test_month_marks_name_the_type_and_status(self):
        services.replace_with_outdoor(self.session)
        response = self.get_page("calendar-month", month="2030-01")
        self.assertContains(response, 'aria-label="Mixed, replaced"')
        self.assertContains(response, 'aria-label="Outdoor, planned"')

    def test_past_sessions_without_a_log_stand_out(self):
        day = self.session.date
        for today, is_overdue in [(day, False), (day + timedelta(days=1), True)]:
            with self.subTest(today), on_day(today):
                week = self.get_page("calendar", week=day)
                month = self.get_page("calendar-month", month="2030-01")
            self.assertEqual("Not logged" in week.content.decode(), is_overdue)
            label = "not logged" if is_overdue else "planned"
            self.assertContains(month, f'aria-label="Mixed, {label}"')

    def test_skipped_sessions_are_not_called_unlogged(self):
        services.skip_session(self.session)
        with on_day(self.session.date + timedelta(days=1)):
            response = self.get_page("calendar", week=self.session.date)
        self.assertContains(response, "Skipped")
        self.assertNotContains(response, "Not logged")

    def test_unreadable_dates_are_not_found(self):
        for name, query in [
            ("calendar", {"week": "soon"}),
            ("calendar", {"week": "2030-02-30"}),
            ("calendar", {"week": "0001-01-01"}),
            ("calendar", {"week": "9999-12-31"}),
            ("calendar-month", {"month": "2030-13"}),
            ("calendar-month", {"month": "0001-01"}),
            ("calendar-month", {"month": "9999-12"}),
            ("session-add", {"day": "soon"}),
        ]:
            with self.subTest(query):
                self.assertEqual(self.get_page(name, **query).status_code, 404)


class CalendarActionTests(PlanningTestCase):
    def refreshed(self):
        return Session.objects.get(pk=self.session.pk)

    def test_move_to_another_week(self):
        day = self.week.start_date + timedelta(days=60)
        self.assertRedirects(
            self.post("session-move", self.session.pk, date=day),
            reverse("logbook:session-detail", args=[self.session.pk]),
        )
        self.assertEqual((self.refreshed().date, self.refreshed().week), (day, self.week))
        response = self.get("week-detail", self.week.pk)
        self.assertEqual(response.context["moved"], [self.session])
        self.assertContains(response, "Finger day")

    def test_move_needs_a_date(self):
        response = self.post("session-move", self.session.pk, date="")
        self.assertIn("date", response.context["form"].errors)

    def test_move_to_a_busy_day_asks_first(self):
        day = self.week.days[2]
        other = create_session(self.week, 2, title="Pull day")
        response = self.post("session-move", self.session.pk, date=day)
        self.assertFormError(response.context["form"], "others", "Choose one.")
        self.assertContains(response, "Also on Wed 9 Jan: Pull day")
        self.assertEqual(self.refreshed().date, self.session.date)

        self.post("session-move", self.session.pk, date=day, others="keep")
        other.refresh_from_db()
        self.assertEqual((self.refreshed().date, other.status), (day, "planned"))

    def test_move_to_a_busy_day_can_skip_the_other_session(self):
        day = self.week.days[2]
        other = create_session(self.week, 2, title="Pull day")
        response = self.client.post(
            self.url("session-move", self.session.pk),
            {"date": day, "others": f"skip-{day}"},
            follow=True,
        )
        self.assertContains(response, "Session moved. Skipped: Pull day.")
        other.refresh_from_db()
        self.assertEqual((self.refreshed().date, other.status), (day, "skipped"))

    def test_changing_the_date_asks_again_before_skipping(self):
        first, second = self.week.days[2], self.week.days[3]
        other = create_session(self.week, 3, title="Pull day")
        response = self.post("session-move", self.session.pk, date=second, others=f"skip-{first}")
        self.assertFormError(response.context["form"], "others", "Choose one.")
        other.refresh_from_db()
        self.assertEqual((self.refreshed().date, other.status), (self.session.date, "planned"))

    def test_move_does_not_ask_about_skipped_sessions(self):
        create_session(self.week, 2, status="skipped")
        self.post("session-move", self.session.pk, date=self.week.days[2])
        self.assertEqual(self.refreshed().date, self.week.days[2])

    def test_skip_and_undo(self):
        self.post("session-skip", self.session.pk)
        self.assertEqual(self.refreshed().status, "skipped")
        self.assertContains(self.get("session-edit", self.session.pk), "Undo skip")
        self.assertContains(self.get("week-detail", self.week.pk), "Skipped")
        self.post("session-undo-skip", self.session.pk)
        self.assertEqual(self.refreshed().status, "planned")

    def test_replace_and_undo(self):
        self.post("session-replace", self.session.pk)
        response = self.get("week-detail", self.week.pk)
        self.assertContains(response, "Finger day")
        self.assertContains(response, "Replaced")
        outdoor = self.refreshed().replacement
        self.assertContains(self.get("session-edit", outdoor.pk), "Finger day")
        self.assertNotContains(self.get("session-edit", outdoor.pk), "No sections yet.")
        self.assertContains(self.get("plan"), "1 session<")

        self.post("session-undo-replace", self.session.pk)
        self.assertEqual(self.refreshed().status, "planned")
        self.assertFalse(Session.objects.filter(kind="outdoor").exists())

    def test_replaced_session_cannot_be_moved_skipped_or_replaced(self):
        self.post("session-replace", self.session.pk)
        data = {"date": self.week.days[5]}
        for name in ("session-move", "session-skip", "session-undo-skip", "session-replace"):
            with self.subTest(name):
                self.post(name, self.session.pk, **data)
                session = self.refreshed()
                self.assertEqual((session.status, session.date), ("replaced", self.session.date))
        self.assertEqual(Session.objects.count(), 2)

    def test_reusable_sessions_have_no_calendar_actions(self):
        reusable = services.save_as_reusable(self.session)
        for name in ("session-move", "session-skip", "session-replace"):
            with self.subTest(name):
                self.assertEqual(self.post(name, reusable.pk).status_code, 404)
        self.assertNotContains(self.get("session-edit", reusable.pk), "Skip<")

    def test_one_off_session_never_joins_the_program(self):
        day = self.session.date
        response = self.client.get(self.url("session-add"), {"day": day})
        self.assertEqual(response.context["form"].initial["date"], day)
        self.post("session-add", title="Extra", kind="strength", date=day)
        one_off = Session.objects.get(title="Extra")
        self.assertEqual((one_off.week, one_off.date, one_off.position), (None, day, 2))
        self.assertNotContains(self.get("week-detail", self.week.pk), "Extra")

        page = self.get("session-edit", one_off.pk)
        self.assertContains(page, f"{self.url('calendar')}?week={MONDAY}")
        self.assertNotContains(page, "Duplicate")
        self.assertRedirects(
            self.post("session-delete", one_off.pk), f"{self.url('calendar')}?week={MONDAY}"
        )

    def test_one_off_session_needs_a_date(self):
        response = self.post("session-add", title="Extra", kind="strength")
        self.assertIn("date", response.context["form"].errors)
