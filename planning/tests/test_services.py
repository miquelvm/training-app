from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from planning import services
from planning.models import Mesocycle, PlannedExercise, Program, Section, Session, Week
from planning.queries import main_program, next_free_monday

from .helpers import (
    MONDAY,
    create_exercise,
    create_program,
    create_section,
    create_session,
    plan_exercise,
)

WEEK = timedelta(days=7)

# A value for every planned field. A new field must be added here.
PLANNED_VALUES = {
    "target_note": "80–90%",
    "notes": "Stop when slow",
    "sets": 3,
    "reps": 4,
    "problems": 5,
    "load_kg": Decimal("20.50"),
    "load_left_kg": Decimal("18.25"),
    "target_rpe": 7,
    "work_s": 10,
    "rep_rest_s": 5,
    "set_rest_s": 90,
    "duration_min": 15,
    "grip": "pinch",
    "edge_mm": 20,
    "grade_min": 2,
    "grade_max": 4,
    "wall": "Slab",
}


def week_dates(program):
    return list(services.program_weeks(program).values_list("start_date", flat=True))


def consecutive(count, start=MONDAY):
    return [start + WEEK * number for number in range(count)]


def week_at(program, block, position):
    return Week.objects.get(
        mesocycle__program=program, mesocycle__position=block, position=position
    )


class ProgramTests(TestCase):
    def test_four_mesocycles_make_28_consecutive_weeks(self):
        program = create_program(week_counts=[8, 8, 6, 6])
        self.assertEqual(week_dates(program), consecutive(28))
        self.assertEqual(list(program.mesocycles.values_list("position", flat=True)), [1, 2, 3, 4])
        self.assertEqual(week_at(program, 2, 1).start_date, MONDAY + WEEK * 8)

    def test_new_start_date_moves_weeks_and_sessions(self):
        program = create_program(week_counts=[2, 1])
        session = create_session(week_at(program, 2, 1), day=3)
        program.start_date = MONDAY + WEEK * 2
        services.save_program(program)
        self.assertEqual(week_dates(program), consecutive(3, MONDAY + WEEK * 2))
        old_date = session.date
        session.refresh_from_db()
        self.assertEqual(session.date, old_date + WEEK * 2)

    def test_overlap_is_refused_everywhere(self):
        first = create_program("First", week_counts=[2])
        create_program("Second", MONDAY + WEEK * 2, week_counts=[2])
        with self.assertRaisesMessage(ValidationError, "Overlaps with Second."):
            services.add_mesocycle(Mesocycle(program=first, name="More"), 1)
        with self.assertRaisesMessage(ValidationError, "Overlaps with Second."):
            services.add_week_after(week_at(first, 1, 1))
        first.start_date = MONDAY + WEEK
        with self.assertRaisesMessage(ValidationError, "Overlaps with Second."):
            services.save_program(first)
        with self.assertRaisesMessage(ValidationError, "Overlaps with First."):
            services.save_program(Program(name="Third", start_date=MONDAY + WEEK))
        self.assertEqual(week_dates(first), consecutive(2))

    def test_deleting_a_mesocycle_moves_later_ones(self):
        program = create_program(week_counts=[2, 3, 1])
        session = create_session(week_at(program, 3, 1))
        services.delete_mesocycle(program.mesocycles.get(position=2))
        self.assertEqual(week_dates(program), consecutive(3))
        self.assertEqual(list(program.mesocycles.values_list("position", flat=True)), [1, 2])
        session.refresh_from_db()
        self.assertEqual(session.date, MONDAY + WEEK * 2)

    def test_main_program_is_the_one_with_this_week(self):
        past = create_program("Past", MONDAY - WEEK * 10, week_counts=[2])
        self.assertEqual(main_program(MONDAY), past)
        future = create_program("Future", MONDAY + WEEK * 5, week_counts=[1])
        self.assertEqual(main_program(MONDAY), future)
        current = create_program("Current", MONDAY - WEEK, week_counts=[2])
        self.assertEqual(main_program(MONDAY + timedelta(days=6)), current)


class WeekTests(TestCase):
    def setUp(self):
        self.program = create_program(week_counts=[2, 2])
        self.first = create_session(week_at(self.program, 1, 1), day=1)
        self.last = create_session(week_at(self.program, 2, 2), day=6)

    def test_adding_a_week_moves_only_later_sessions(self):
        new_week = services.add_week_after(week_at(self.program, 1, 1))
        self.assertEqual((new_week.position, new_week.start_date), (2, MONDAY + WEEK))
        self.assertEqual(week_dates(self.program), consecutive(5))
        old_dates = self.first.date, self.last.date
        self.first.refresh_from_db()
        self.last.refresh_from_db()
        self.assertEqual((self.first.date, self.last.date), (old_dates[0], old_dates[1] + WEEK))

    def test_removing_a_week_moves_later_ones_back(self):
        services.remove_week(week_at(self.program, 1, 1))
        self.assertEqual(week_dates(self.program), consecutive(3))
        self.assertEqual(week_at(self.program, 1, 1).start_date, MONDAY)
        self.assertFalse(Session.objects.filter(pk=self.first.pk).exists())
        old_date = self.last.date
        self.last.refresh_from_db()
        self.assertEqual(self.last.date, old_date - WEEK)

    def test_the_only_week_cannot_be_removed(self):
        week = create_program("Other", MONDAY + WEEK * 9, [1]).mesocycles.get().weeks.get()
        with self.assertRaises(ValidationError):
            services.remove_week(week)
        self.assertTrue(Week.objects.filter(pk=week.pk).exists())


class CopyTests(TestCase):
    def setUp(self):
        self.program = create_program(week_counts=[8, 1])
        self.week = week_at(self.program, 1, 1)
        self.session = create_session(self.week, day=2, is_high=True, notes="Slow")
        self.section = create_section(self.session, rounds=3, notes="Easy")
        self.exercise = create_exercise()
        self.planned = plan_exercise(self.section, self.exercise, **PLANNED_VALUES)

    def assertCopied(self, copy):
        self.assertNotEqual(copy.pk, self.session.pk)
        self.assertEqual(
            (copy.title, copy.kind, copy.is_high, copy.notes),
            ("Test session", "mixed", True, "Slow"),
        )
        section = copy.sections.get()
        self.assertEqual((section.name, section.rounds, section.notes), ("Main", 3, "Easy"))
        planned = section.exercises.get()
        self.assertNotEqual(planned.pk, self.planned.pk)
        self.assertEqual(planned.exercise, self.exercise)
        self.assertEqual({name: getattr(planned, name) for name in PLANNED_VALUES}, PLANNED_VALUES)

    def test_copy_values_cover_every_planned_field(self):
        fields = {field.name for field in PlannedExercise._meta.concrete_fields}
        self.assertEqual(fields - set(PLANNED_VALUES), {"id", "section", "position", "exercise"})

    def test_filling_seven_weeks_keeps_the_weekday(self):
        targets = self.week.mesocycle.weeks.exclude(pk=self.week.pk)
        with self.assertNumQueries(10):
            services.fill_weeks(self.week, targets)
        for week in targets:
            copy = week.sessions.get()
            self.assertEqual(copy.date, week.start_date + timedelta(days=2))
            self.assertCopied(copy)

    def test_editing_a_copied_week_keeps_the_original(self):
        services.fill_weeks(self.week, [week_at(self.program, 1, 2)])
        copy = week_at(self.program, 1, 2).sessions.get()
        PlannedExercise.objects.filter(section__session=copy).update(sets=9)
        copy.sections.get().delete()
        self.session.refresh_from_db()
        self.assertOriginalUnchanged()

    def assertOriginalUnchanged(self):
        self.planned.refresh_from_db()
        self.assertEqual(self.planned.sets, 3)
        self.assertEqual(self.session.sections.count(), 1)

    def test_weeks_with_sessions_are_not_filled(self):
        busy = week_at(self.program, 1, 3)
        create_session(busy, title="Mine")
        with self.assertRaises(ValidationError):
            services.fill_weeks(self.week, [week_at(self.program, 1, 2), busy])
        self.assertEqual(Session.objects.count(), 2)

    def test_other_mesocycles_are_not_filled(self):
        with self.assertRaises(ValidationError):
            services.fill_weeks(self.week, [week_at(self.program, 2, 1)])

    def test_copies_start_as_planned_and_replace_nothing(self):
        outdoor = services.replace_with_outdoor(self.session)
        self.session.refresh_from_db()
        for original in (self.session, outdoor):
            for copy in (
                services.copy_session(original, self.week, self.session.date),
                services.save_as_reusable(original),
            ):
                with self.subTest(original=original.title, reusable=copy.is_reusable):
                    copy.refresh_from_db()
                    self.assertEqual((copy.status, copy.replaces), ("planned", None))

    def test_filling_copies_the_plan_and_not_what_happened(self):
        services.replace_with_outdoor(self.session)
        skipped = create_session(self.week, day=4, title="Skipped one", status="skipped")
        moved = create_session(self.week, day=5, title="Moved one")
        services.move_session(moved, self.week.start_date + timedelta(days=8))
        target = week_at(self.program, 1, 3)
        services.fill_weeks(self.week, [target])
        self.assertEqual(
            list(target.sessions.values_list("title", "status", "date")),
            [
                ("Moved one", "planned", target.days[1]),
                ("Test session", "planned", target.days[2]),
                (skipped.title, "planned", target.days[4]),
            ],
        )

    def test_duplicate_goes_last_on_its_day(self):
        copy = services.copy_session(self.session, self.week, self.session.date)
        self.assertEqual(copy.position, 2)
        self.assertCopied(copy)

    def test_reusable_session_and_its_copies_are_independent(self):
        reusable = services.save_as_reusable(self.session)
        self.assertEqual((reusable.week, reusable.date), (None, None))
        self.assertCopied(reusable)
        week = week_at(self.program, 1, 5)
        used = services.copy_session(reusable, week, week.start_date)
        self.assertFalse(used.is_reusable)

        PlannedExercise.objects.filter(section__session=reusable).update(sets=9)
        reusable.delete()
        self.assertCopied(used)
        self.assertOriginalUnchanged()


class RepeatTests(TestCase):
    def setUp(self):
        self.program = create_program(week_counts=[2, 3])
        Program.objects.update(goal="Stronger", notes="Rest well")
        self.program.refresh_from_db()
        self.block = self.program.mesocycles.get(position=2)
        Mesocycle.objects.filter(pk=self.block.pk).update(focus="Power", notes="Short")
        self.block.refresh_from_db()
        Week.objects.filter(mesocycle=self.block, position=3).update(label="Easy", is_deload=True)
        self.exercise = create_exercise()
        for week in services.program_weeks(self.program):
            section = create_section(create_session(week, day=2, is_high=True), rounds=2)
            plan_exercise(section, self.exercise, **PLANNED_VALUES)
        self.start = MONDAY + WEEK * 10

    def plan(self, mesocycles, start):
        """Everything planned, with dates counted from the start."""
        sessions = Session.objects.filter(week__mesocycle__in=mesocycles)
        return {
            "mesocycles": [(m.name, m.focus, m.notes) for m in mesocycles],
            "weeks": [
                (week.position, week.label, week.is_deload, week.start_date - start)
                for week in Week.objects.filter(mesocycle__in=mesocycles)
            ],
            "sessions": [
                (session.title, session.is_high, session.status, session.date - start)
                for session in sessions
            ],
            "exercises": list(
                PlannedExercise.objects.filter(section__session__in=sessions)
                .order_by("section__session__date")
                .values("section__name", "section__rounds", "exercise", *PLANNED_VALUES)
            ),
        }

    def repeat(self, start=None):
        return services.repeat_program(self.program, "Again", start or self.start)

    def test_repeated_program_has_the_same_plan_from_its_new_start(self):
        original = self.plan(self.program.mesocycles.all(), MONDAY)
        copy = self.repeat()
        copy.refresh_from_db()
        self.assertEqual(
            (copy.name, copy.goal, copy.notes, copy.start_date),
            ("Again", "Stronger", "Rest well", self.start),
        )
        self.assertEqual(len(original["exercises"]), 5)
        self.assertEqual(self.plan(copy.mesocycles.all(), self.start), original)
        self.assertEqual(self.plan(self.program.mesocycles.all(), MONDAY), original)
        self.assertEqual(list(copy.mesocycles.values_list("position", flat=True)), [1, 2])

    def test_repeated_mesocycle_goes_last_in_its_program(self):
        first = self.program.mesocycles.get(position=1)
        original = self.plan([self.block], MONDAY + WEEK * 2)
        services.repeat_mesocycle(first, "Block 1")
        copy = services.repeat_mesocycle(self.block, self.block.name)
        self.assertEqual((copy.program, copy.position), (self.program, 4))
        self.assertEqual(self.plan([copy], MONDAY + WEEK * 7), original)
        self.assertEqual(self.plan([self.block], MONDAY + WEEK * 2), original)
        self.assertEqual(week_dates(self.program), consecutive(10))

    def test_editing_the_copy_keeps_the_original(self):
        original = self.plan(self.program.mesocycles.all(), MONDAY)
        copy = self.repeat()
        PlannedExercise.objects.filter(section__session__week__mesocycle__program=copy).update(
            sets=9
        )
        copy.start_date += WEEK
        services.save_program(copy)
        services.delete_mesocycle(copy.mesocycles.first())
        self.assertEqual(self.plan(self.program.mesocycles.all(), MONDAY), original)
        services.delete_program(copy)
        self.assertEqual(self.plan(self.program.mesocycles.all(), MONDAY), original)

    def test_changes_made_along_the_way_are_not_repeated(self):
        skipped, moved, replaced, *_ = Session.objects.order_by("date")
        services.skip_session(skipped)
        services.move_session(moved, moved.date + timedelta(days=6))
        services.replace_with_outdoor(replaced)
        create_session(date=MONDAY, title="One-off")
        copy = self.repeat()
        sessions = Session.objects.filter(week__mesocycle__program=copy)
        self.assertEqual(
            list(sessions.values_list("title", "status", "week__start_date", "date")),
            [
                ("Test session", "planned", start, start + timedelta(days=day))
                for start, day in zip(consecutive(5, self.start), [2, 1, 2, 2, 2], strict=True)
            ],
        )
        self.assertEqual(Session.objects.filter(title="One-off").count(), 1)

    def test_overlap_is_refused_and_nothing_is_saved(self):
        def refuse(message, repeat):
            with self.assertRaisesMessage(ValidationError, message):
                repeat()
            self.assertEqual(Program.objects.exclude(name="Next").count(), 1)
            self.assertEqual(Mesocycle.objects.filter(program=self.program).count(), 2)
            self.assertEqual(services.program_weeks(self.program).count(), 5)
            self.assertEqual(Session.objects.count(), 5)

        refuse("Overlaps with Test cycle.", lambda: self.repeat(MONDAY + WEEK * 4))
        create_program("Next", MONDAY + WEEK * 7, week_counts=[1])
        refuse("Overlaps with Next.", lambda: self.repeat(MONDAY + WEEK * 5))
        refuse("Overlaps with Next.", lambda: services.repeat_mesocycle(self.block, "More"))

    def test_program_without_mesocycles_can_be_repeated(self):
        empty = create_program("Empty", MONDAY + WEEK * 20)
        copy = services.repeat_program(empty, "Empty", MONDAY + WEEK * 30)
        self.assertEqual(copy.mesocycles.count(), 0)

    def test_queries_do_not_grow_with_weeks(self):
        with CaptureQueriesContext(connection) as small:
            self.repeat()
        services.repeat_mesocycle(self.block, "More")
        with CaptureQueriesContext(connection) as large:
            self.repeat(MONDAY + WEEK * 20)
        self.assertEqual(len(large), len(small))

    def test_next_free_monday_follows_every_program(self):
        self.assertEqual(next_free_monday(MONDAY), MONDAY + WEEK * 5)
        self.assertEqual(next_free_monday(self.start), self.start)
        self.assertEqual(next_free_monday(self.start + timedelta(days=1)), self.start + WEEK)
        services.delete_program(self.program)
        self.assertEqual(next_free_monday(MONDAY), MONDAY)


class ChangeTests(TestCase):
    def setUp(self):
        self.program = create_program(week_counts=[2])
        self.week = week_at(self.program, 1, 1)
        self.session = create_session(self.week, day=2)
        self.others = [create_session(self.week, day=day) for day in (2, 3, 4)]

    def state(self, sessions):
        fields = ("pk", "week", "date", "position", "status", "title")
        return list(
            Session.objects.filter(pk__in=[s.pk for s in sessions]).order_by("pk").values(*fields)
        )

    def test_moving_changes_only_the_date_of_that_session(self):
        before = self.state(self.others)
        day = self.week.start_date + timedelta(days=10)
        services.move_session(self.session, day)
        self.session.refresh_from_db()
        self.assertEqual((self.session.date, self.session.week), (day, self.week))
        self.assertEqual(self.state(self.others), before)

    def test_moved_session_goes_last_on_its_day(self):
        services.move_session(self.session, self.week.days[3])
        self.assertEqual(self.session.position, 2)

    def test_moving_to_the_same_day_keeps_the_order(self):
        services.move_session(self.session, self.session.date)
        self.session.refresh_from_db()
        self.assertEqual(self.session.position, 1)

    def test_outdoor_replacement_keeps_the_original(self):
        before = self.state(self.others)
        create_section(self.session)
        outdoor = services.replace_with_outdoor(self.session)
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, "replaced")
        self.assertEqual(self.session.sections.count(), 1)
        self.assertEqual(
            (outdoor.replaces, outdoor.kind, outdoor.status, outdoor.week, outdoor.date),
            (self.session, "outdoor", "planned", self.week, self.session.date),
        )
        self.assertFalse(outdoor.sections.exists())
        self.assertEqual(self.state(self.others), before)

    def test_only_planned_sessions_are_replaced(self):
        # The second try uses an instance that still says "planned", like a double tap.
        services.replace_with_outdoor(self.session)
        skipped = create_session(self.week, status="skipped")
        for session in (self.session, skipped):
            with self.subTest(session.status), self.assertRaises(ValidationError):
                services.replace_with_outdoor(session)
        self.assertEqual(Session.objects.filter(kind="outdoor").count(), 1)

    def test_deleting_the_outdoor_session_restores_the_original(self):
        services.delete_session(services.replace_with_outdoor(self.session))
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, "planned")

    def test_deleting_the_original_keeps_the_outdoor_session(self):
        outdoor = services.replace_with_outdoor(self.session)
        services.delete_session(self.session)
        outdoor.refresh_from_db()
        self.assertIsNone(outdoor.replaces)

    def test_program_with_a_replacement_can_be_deleted(self):
        services.replace_with_outdoor(self.session)
        self.program.delete()
        self.assertFalse(Session.objects.exists())


class OrderTests(TestCase):
    def setUp(self):
        self.session = create_session(is_reusable=True)
        self.warm_up = create_section(self.session, "Warm-up", 1)
        self.main = create_section(self.session, "Main", 2)
        for number, name in enumerate("ABC", start=1):
            plan_exercise(self.warm_up, create_exercise(f"Test {name}"), number)
        plan_exercise(self.main, create_exercise("Test D"), 1)

    def order(self):
        return [
            [planned.exercise.name[-1] for planned in section.exercises.all()]
            for section in self.session.sections.all()
        ]

    def move(self, name, step):
        services.move_exercise(PlannedExercise.objects.get(exercise__name=f"Test {name}"), step)

    def test_move_inside_a_section(self):
        self.move("C", -1)
        self.assertEqual(self.order(), [["A", "C", "B"], ["D"]])

    def test_move_past_the_edge_changes_section(self):
        self.move("C", 1)
        self.assertEqual(self.order(), [["A", "B"], ["C", "D"]])
        self.move("C", -1)
        self.assertEqual(self.order(), [["A", "B", "C"], ["D"]])

    def test_first_and_last_stay(self):
        self.move("A", -1)
        self.move("D", 1)
        services.move_section(self.warm_up, -1)
        services.move_section(self.main, 1)
        self.assertEqual(self.order(), [["A", "B", "C"], ["D"]])

    def test_move_section(self):
        services.move_section(self.main, -1)
        self.assertEqual(self.order(), [["D"], ["A", "B", "C"]])

    def test_deleting_closes_the_gap(self):
        services.delete_planned_exercise(PlannedExercise.objects.get(exercise__name="Test A"))
        self.assertEqual(list(self.warm_up.exercises.values_list("position", flat=True)), [1, 2])
        services.delete_section(self.warm_up)
        self.assertEqual(Section.objects.get().position, 1)
