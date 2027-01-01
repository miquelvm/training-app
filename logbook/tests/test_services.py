from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase

from logbook import services
from logbook.models import ClimbTally, ExerciseLog, NamedClimb, SessionLog
from planning import services as planning_services
from planning.models import PlannedExercise, Session, Week
from planning.tests.helpers import (
    create_exercise,
    create_program,
    create_section,
    create_session,
    plan_exercise,
)

from .helpers import entries_of, log_session


class LogTestCase(TestCase):
    def setUp(self):
        self.session = create_session(date=date(2030, 1, 7))
        self.section = create_section(self.session, rounds=2)

    def plan(self, name="Test lift", kind="strength", per_hand=False, **values):
        exercise = create_exercise(name, kind, per_hand=per_hand)
        return plan_exercise(self.section, exercise, **values)

    def entry(self, name="Test lift"):
        return entries_of(self.session)[name]

    def values(self, *fields, name="Test lift"):
        return [tuple(getattr(each, field) for field in fields) for each in self.entry(name).sets]


class DoneTests(LogTestCase):
    def test_done_copies_the_plan_for_every_round(self):
        self.plan(sets=2, reps=5, load_kg=60, target_rpe=8)
        services.answer(self.entry(), True)
        self.assertEqual(
            self.values("number", "side", "reps", "load_kg", "rpe"),
            [(number, "both", 5, 60, 8) for number in range(1, 5)],
        )
        self.assertTrue(self.entry().done)

    def test_done_per_hand_uses_the_left_load(self):
        self.plan(kind="hang", per_hand=True, sets=1, work_s=7, load_kg=40, load_left_kg=35)
        services.answer(self.entry(), True)
        self.assertEqual(
            self.values("number", "side", "seconds", "load_kg"),
            [(1, "left", 7, 35), (1, "right", 7, 40), (2, "left", 7, 35), (2, "right", 7, 40)],
        )

    def test_done_per_hand_without_a_left_load_uses_the_same(self):
        self.plan(kind="hang", per_hand=True, sets=1, load_kg=40)
        services.answer(self.entry(), True)
        self.assertEqual(self.values("load_kg"), [(40,)] * 4)

    def test_timed_minutes_become_seconds(self):
        self.plan(kind="timed", sets=1, duration_min=12)
        services.answer(self.entry(), True)
        self.assertEqual(self.values("seconds"), [(720,), (720,)])

    def test_no_sets_without_planned_sets_or_for_climbing(self):
        self.plan("Warm-up walk", "timed", duration_min=25)
        self.plan("Test circuit", "climbing", sets=4, problems=4)
        services.log_all_as_planned(self.session)
        for name in ["Warm-up walk", "Test circuit"]:
            self.assertTrue(self.entry(name).done)
            self.assertEqual(self.entry(name).sets, [])

    def log_earlier(self, exercise, sets, days=7, done=True, session_kind="mixed", **planned):
        """`sets` holds (side, reps, load)."""
        session = create_session(date=self.session.date - timedelta(days=days))
        Session.objects.filter(pk=session.pk).update(kind=session_kind)
        plan = plan_exercise(create_section(session), exercise, **planned)
        log = log_session(session).exercise_logs.create(
            exercise=exercise,
            planned_exercise=plan,
            position=1,
            done=done,
            grip=plan.grip,
            edge_mm=plan.edge_mm,
        )
        for number, (side, reps, load) in enumerate(sets, start=1):
            log.sets.create(number=number, side=side, reps=reps, load_kg=load)

    def last_summary(self):
        return self.entry().last_summary.replace("\N{NO-BREAK SPACE}", " ")

    def test_done_fills_the_last_load_of_a_lift(self):
        exercise = self.plan(sets=1, reps=5).exercise
        self.log_earlier(exercise, [("both", 5, 90)], days=14)
        self.log_earlier(exercise, [("both", 5, 60), ("both", 3, 62.5), ("both", 5, 50)])
        self.log_earlier(exercise, [("both", 5, 99)], days=3, done=False)
        self.log_earlier(exercise, [("both", 5, 99)], days=-7)
        self.assertEqual(self.last_summary(), "3 × 62.5 kg · 31 Dec")
        services.log_all_as_planned(self.session)
        self.assertEqual(self.values("reps", "load_kg"), [(5, 62.5), (5, 62.5)])
        # The plan itself still has no load.
        self.assertNotIn("kg", self.entry().comparison[0][1])

    def test_planned_load_comes_before_the_last_one(self):
        self.log_earlier(self.plan(sets=1, load_kg=40).exercise, [("both", 5, 60)])
        services.answer(self.entry(), True)
        self.assertEqual(self.values("load_kg"), [(40,), (40,)])

    def test_last_load_is_separate_for_each_hand(self):
        exercise = self.plan(per_hand=True, sets=1).exercise
        self.log_earlier(exercise, [("left", 8, 20), ("right", 8, 22.5)])
        services.answer(self.entry(), True)
        self.assertEqual(self.values("side", "load_kg"), [("left", 20), ("right", 22.5)] * 2)

    def test_last_load_of_a_hang_is_shown_for_its_grip_but_not_filled(self):
        exercise = self.plan(kind="hang", per_hand=True, sets=1, grip="half_crimp").exercise
        self.log_earlier(
            exercise, [("left", None, 35), ("right", None, 40)], days=14, grip="half_crimp"
        )
        self.log_earlier(exercise, [("both", None, 30)], grip="open_hand")
        self.assertEqual(self.last_summary(), "left 35 kg, right 40 kg · 24 Dec")
        services.answer(self.entry(), True)
        self.assertEqual(self.values("load_kg"), [(None,)] * 4)

    def test_last_load_is_separate_for_each_edge(self):
        exercise = self.plan(kind="hang", sets=1, edge_mm=20).exercise
        self.log_earlier(exercise, [("both", None, 40)], days=14, edge_mm=20)
        self.log_earlier(exercise, [("both", None, 25)], edge_mm=10)
        self.assertEqual(self.last_summary(), "40 kg · 24 Dec")

    def test_done_in_a_test_session_fills_no_load(self):
        exercise = self.plan(sets=1, reps=3).exercise
        self.log_earlier(exercise, [("both", 5, 60)])
        Session.objects.filter(pk=self.session.pk).update(kind="test")
        self.session.refresh_from_db()
        self.assertEqual(self.last_summary(), "5 × 60 kg · 31 Dec")
        services.answer(self.entry(), True)
        self.assertEqual(self.values("reps", "load_kg"), [(3, None), (3, None)])

    def test_tested_lift_is_not_the_last_load(self):
        exercise = self.plan(sets=1, reps=5).exercise
        self.log_earlier(exercise, [("both", 5, 60)], days=14)
        self.log_earlier(exercise, [("both", 3, 90)], session_kind="test")
        self.assertEqual(self.last_summary(), "5 × 60 kg · 24 Dec")
        services.answer(self.entry(), True)
        self.assertEqual(self.values("load_kg"), [(60,), (60,)])

    def test_tested_hang_is_the_last_load(self):
        exercise = self.plan(kind="hang", sets=1).exercise
        self.log_earlier(exercise, [("both", None, 30)], days=14)
        self.log_earlier(exercise, [("both", None, 45)], session_kind="test")
        self.assertEqual(self.last_summary(), "45 kg · 31 Dec")

    def test_done_twice_keeps_entered_values(self):
        self.plan(sets=1, reps=5)
        services.answer(self.entry(), True)
        self.entry().log.sets.update(reps=3)
        services.answer(self.entry(), False)
        self.assertEqual(self.values("reps"), [(3,), (3,)])
        services.answer(self.entry(), True)
        self.assertEqual(self.values("reps"), [(3,), (3,)])

    def test_all_as_planned_leaves_answers_alone(self):
        self.plan(sets=1, reps=5)
        self.plan("Test row", sets=1, reps=8)
        services.answer(self.entry(), False)
        services.log_all_as_planned(self.session)
        self.assertIs(self.entry().done, False)
        self.assertEqual(self.values("reps", name="Test row"), [(8,), (8,)])


class SetTests(LogTestCase):
    def test_new_set_is_like_the_last_one(self):
        self.plan(kind="hang", per_hand=True, sets=1, work_s=7)
        services.answer(self.entry(), True)
        services.add_set(self.entry())
        self.assertEqual(
            self.values("number", "side", "seconds")[-2:], [(3, "left", 7), (3, "right", 7)]
        )
        services.remove_last_set(self.entry())
        self.assertEqual(len(self.entry().sets), 4)

    def test_added_exercise_starts_with_an_empty_set(self):
        log = services.add_exercise(self.session, create_exercise(per_hand=True))
        services.add_set(self.entry())
        self.assertEqual(self.values("side", "reps"), [("left", None), ("right", None)])
        log.refresh_from_db()
        self.assertTrue(log.done)

    def test_only_added_exercises_are_removed(self):
        self.plan(sets=1)
        with self.assertRaises(ValidationError):
            services.remove_added_exercise(self.entry())
        services.add_exercise(self.session, create_exercise("Test dip"))
        services.remove_added_exercise(self.entry("Test dip"))
        self.assertEqual(list(entries_of(self.session)), ["Test lift"])


class TallyTests(LogTestCase):
    def test_planned_and_logged_grades_are_listed(self):
        self.plan(kind="climbing", grade_min=4, grade_max=6)
        self.assertEqual([tally.grade for tally in self.entry().tallies], [4, 5, 6])
        services.add_grade(self.entry(), 8)
        self.assertEqual([tally.grade for tally in self.entry().tallies], [4, 5, 6, 8])
        self.assertNotIn(8, self.entry().other_grades)
        self.assertEqual(self.entry().logged_tallies, [])

    def test_saving_a_count_marks_done(self):
        self.plan(kind="climbing", grade_min=4)
        services.save_tallies(self.entry(), [ClimbTally(grade=4, flashes=2)])
        self.assertTrue(self.entry().done)
        self.assertEqual(self.entry().logged_tallies[0].flashes, 2)


class LogStateTests(LogTestCase):
    def test_finish_needs_an_outcome(self):
        with self.assertRaisesMessage(ValidationError, "Choose an outcome."):
            services.finish(self.session)
        log = services.open_log(self.session)
        with self.assertRaisesMessage(ValidationError, "Choose an outcome."):
            services.finish(Session.objects.get(pk=self.session.pk))
        SessionLog.objects.filter(pk=log.pk).update(outcome="great")
        services.finish(Session.objects.get(pk=self.session.pk))
        self.assertTrue(Session.objects.get(pk=self.session.pk).is_completed)

    def test_completed_log_refuses_every_change(self):
        self.plan(sets=1, reps=5)
        self.plan("Test climb", "climbing", grade_min=4)
        services.log_all_as_planned(self.session)
        added = services.add_exercise(self.session, create_exercise("Test dip"))
        SessionLog.objects.update(outcome="ok")
        services.finish(Session.objects.get(pk=self.session.pk))
        lift, climb = self.entry(), self.entry("Test climb")
        for change in [
            lambda: services.answer(lift, False),
            lambda: services.log_all_as_planned(self.session),
            lambda: services.save_sets(lift, []),
            lambda: services.add_set(lift),
            lambda: services.remove_last_set(lift),
            lambda: services.save_tallies(climb, [ClimbTally(grade=4, sends=1)]),
            lambda: services.add_grade(climb, 5),
            lambda: services.save_details(lift, [], notes="Late"),
            lambda: services.add_exercise(self.session, added.exercise),
            lambda: services.remove_added_exercise(self.entry("Test dip")),
            lambda: services.add_climb(self.session, NamedClimb(name="Test arete", grade=4)),
        ]:
            with self.assertRaisesMessage(ValidationError, "Reopen the log first."):
                change()
        self.assertFalse(NamedClimb.objects.exists())
        services.reopen(self.session)
        services.answer(self.entry(), False)

    def test_only_planned_dated_sessions_are_logged(self):
        skipped = create_session(date=date(2030, 1, 8), status=Session.Status.SKIPPED)
        for session in [skipped, create_session(is_reusable=True)]:
            with self.assertRaises(ValidationError):
                services.open_log(session)
        self.assertFalse(SessionLog.objects.exists())

    def test_deleting_a_log_frees_the_session(self):
        self.plan(sets=1)
        services.log_all_as_planned(self.session)
        services.delete_log(self.session)
        planning_services.delete_session(Session.objects.get(pk=self.session.pk))


class ProtectionTests(TestCase):
    """A log, complete or not, stops plan changes that would move or delete its session."""

    def setUp(self):
        self.program = create_program(week_counts=[2, 2])
        self.weeks = list(Week.objects.order_by("start_date"))
        self.session = create_session(self.weeks[2])
        log_session(self.session, completed=False)
        self.session = Session.objects.get(pk=self.session.pk)

    def assert_nothing_moved(self, change):
        with self.assertRaisesMessage(ValidationError, "Block 2, Week 1 has a logged session."):
            change()
        self.assertEqual(
            list(Week.objects.order_by("start_date").values_list("pk", "start_date")),
            [(week.pk, week.start_date) for week in self.weeks],
        )
        self.assertEqual(Session.objects.get().date, self.session.date)

    def test_program_start_cannot_change(self):
        self.program.start_date = date(2030, 1, 14)
        self.assert_nothing_moved(lambda: planning_services.save_program(self.program))

    def test_program_and_mesocycle_cannot_be_deleted(self):
        first, second = self.program.mesocycles.all()
        for change in [
            lambda: planning_services.delete_program(self.program),
            lambda: planning_services.delete_mesocycle(second),
            lambda: planning_services.delete_mesocycle(first),
        ]:
            self.assert_nothing_moved(change)

    def test_weeks_before_it_cannot_be_added_or_removed(self):
        for change in [
            lambda: planning_services.add_week_after(self.weeks[0]),
            lambda: planning_services.remove_week(self.weeks[0]),
            lambda: planning_services.remove_week(self.weeks[2]),
        ]:
            self.assert_nothing_moved(change)

    def test_later_weeks_can_still_change(self):
        planning_services.add_week_after(self.weeks[2])
        self.assertEqual(Session.objects.get().date, self.session.date)

    def test_session_cannot_be_deleted_skipped_or_replaced(self):
        for change in [
            planning_services.delete_session,
            planning_services.skip_session,
            planning_services.replace_with_outdoor,
        ]:
            with self.assertRaisesMessage(ValidationError, "Delete the log first."):
                change(self.session)

    def test_only_a_partial_log_lets_the_session_move(self):
        planning_services.move_session(self.session, date(2030, 1, 25))
        SessionLog.objects.all().delete()
        log_session(self.session)
        with self.assertRaisesMessage(ValidationError, "Reopen the log first."):
            planning_services.move_session(
                Session.objects.get(pk=self.session.pk), date(2030, 1, 26)
            )

    def test_moving_to_its_day_never_skips_it(self):
        moved = create_session(date=date(2030, 1, 25))
        planning_services.move_session(moved, self.session.date, skip_others=True)
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, "planned")

    def test_copies_have_no_log(self):
        copy = planning_services.copy_session(self.session, self.weeks[3], self.weeks[3].days[0])
        self.assertFalse(Session.objects.get(pk=copy.pk).is_logged)

    def test_repeating_keeps_the_logs_and_copies_none(self):
        log = SessionLog.objects.values().get()
        block = self.weeks[2].mesocycle
        planning_services.repeat_mesocycle(block, "Block 2")
        planning_services.repeat_program(self.program, "Again", date(2030, 6, 3))
        self.assertEqual(Session.objects.count(), 4)
        self.assertEqual(SessionLog.objects.values().get(), log)
        self.assertEqual(Session.objects.get(log__isnull=False), self.session)


class HoldTests(LogTestCase):
    """The grip and edge belong to the log, not only to the plan."""

    def setUp(self):
        super().setUp()
        self.planned = self.plan(kind="hang", sets=1, load_kg=30, grip="half_crimp", edge_mm=20)
        services.answer(self.entry(), True)

    def logged_hold(self):
        log = ExerciseLog.objects.get()
        return log.grip, log.edge_mm

    def finish(self):
        SessionLog.objects.update(outcome="ok")
        services.finish(Session.objects.get(pk=self.session.pk))

    def test_removing_the_exercise_from_the_plan_keeps_the_hold(self):
        planning_services.delete_planned_exercise(self.planned)
        self.assertEqual(self.logged_hold(), ("half_crimp", 20))
        self.finish()
        self.assertEqual(self.logged_hold(), ("half_crimp", 20))
        self.assertEqual(self.entry().added_hold, "Half crimp · 20 mm")

    def test_finish_takes_over_a_corrected_plan(self):
        self.finish()
        services.reopen(self.session)
        PlannedExercise.objects.update(grip="open_hand", edge_mm=15)
        self.finish()
        self.assertEqual(self.logged_hold(), ("open_hand", 15))
