from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase

from library.models import Exercise
from planning.models import KIND_FIELDS, RANGES, PlannedExercise, Session

from .helpers import (
    MONDAY,
    create_exercise,
    create_program,
    create_section,
    create_session,
    plan_exercise,
)


class ConstraintTests(TestCase):
    def assertRefused(self, create, **values):
        with self.subTest(values), self.assertRaises(IntegrityError), transaction.atomic():
            create(**values)

    def test_only_reusable_sessions_have_no_date(self):
        week = create_program(week_counts=[1]).mesocycles.get().weeks.get()

        def create(**values):
            Session.objects.create(title="Test", kind="mixed", **values)

        create(is_reusable=True)
        create(date=MONDAY)
        self.assertRefused(create, is_reusable=False)
        self.assertRefused(create, is_reusable=True, date=MONDAY)
        self.assertRefused(create, is_reusable=True, week=week)

    def test_planned_numbers_stay_in_range(self):
        section = create_section(create_session(is_reusable=True))
        exercise = create_exercise()

        def create(**values):
            plan_exercise(section, exercise, **values)

        for name, (lowest, highest) in RANGES.items():
            create(**{name: lowest})
            create(**{name: highest})
            self.assertRefused(create, **{name: highest + 1})
            if lowest:
                self.assertRefused(create, **{name: lowest - 1})
        self.assertRefused(create, load_kg=Decimal("-0.5"))
        self.assertRefused(create, grade_min=5, grade_max=4)


class SummaryTests(SimpleTestCase):
    def summary(self, kind, per_hand=False, **values):
        exercise = Exercise(name="Test", kind=kind, per_hand=per_hand)
        return PlannedExercise(exercise=exercise, **values).summary

    def test_every_type_can_be_empty(self):
        for kind in KIND_FIELDS:
            with self.subTest(kind):
                self.assertEqual(self.summary(kind), "")

    def test_strength(self):
        self.assertEqual(
            self.summary("strength", sets=4, reps=6, load_kg=Decimal("60.00"), set_rest_s=180),
            "4 × 6 · 60 kg · Rest 3 min",
        )
        self.assertEqual(self.summary("strength", reps=12, target_rpe=8), "12 reps · RPE 8")
        self.assertEqual(self.summary("strength", sets=3, load_kg=Decimal("0")), "3 sets · 0 kg")

    def test_hang(self):
        self.assertEqual(
            self.summary(
                "hang",
                sets=6,
                reps=5,
                work_s=7,
                rep_rest_s=3,
                load_kg=Decimal("20.00"),
                load_left_kg=Decimal("18.75"),
                grip="half_crimp",
                edge_mm=20,
            ),
            "6 × 5 × 7 s · 3 s off · 20 kg, left 18.75 kg · Half crimp · 20 mm",
        )

    def test_climbing(self):
        self.assertEqual(
            self.summary("climbing", sets=3, problems=4, grade_min=2, grade_max=3, wall="Slab"),
            "3 × 4 problems · V2–V3 · Slab",
        )
        self.assertEqual(
            self.summary("climbing", sets=2, work_s=30, rep_rest_s=30, grade_min=2),
            "2 × 30 s on / 30 s off · V2+",
        )
        self.assertEqual(
            self.summary("climbing", duration_min=20, grade_max=0), "20 min · Up to V0"
        )

    def test_timed(self):
        self.assertEqual(self.summary("timed", sets=2, work_s=45), "2 × 45 s")
        self.assertEqual(self.summary("timed", duration_min=5), "5 min")
        self.assertEqual(self.summary("timed", True, sets=2, work_s=45), "2 × 45 s · Per hand")
