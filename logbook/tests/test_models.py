from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from logbook.models import ClimbAttempt, ClimbTally, NamedClimb, SessionLog, SetLog
from planning.tests.helpers import (
    create_exercise,
    create_section,
    create_session,
    plan_exercise,
)


class ConstraintTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.session = create_session(date=date(2030, 1, 7))
        cls.exercise = create_exercise()
        cls.planned = plan_exercise(create_section(cls.session), cls.exercise, sets=3)
        cls.log = SessionLog.objects.create(session=cls.session)
        cls.exercise_log = cls.log.exercise_logs.create(
            planned_exercise=cls.planned, exercise=cls.exercise, position=1
        )

    def assert_refused(self, action):
        with self.assertRaises(IntegrityError), transaction.atomic():
            action()

    def test_completing_needs_an_outcome(self):
        logs = SessionLog.objects.filter(pk=self.log.pk)
        self.assert_refused(lambda: logs.update(completed_at=timezone.now()))
        logs.update(completed_at=timezone.now(), outcome="ok")

    def test_values_stay_in_range(self):
        for values in [{"readiness": 6}, {"readiness": 0}, {"rpe": 11}]:
            with self.subTest(values):
                logs = SessionLog.objects.filter(pk=self.log.pk)
                self.assert_refused(lambda logs=logs, values=values: logs.update(**values))
        for values in [{"reps": 101}, {"load_kg": 501}, {"rpe": 0}, {"seconds": 36001}]:
            with self.subTest(values):
                new = SetLog(exercise_log=self.exercise_log, number=1, **values)
                self.assert_refused(new.save)
        self.assert_refused(ClimbTally(exercise_log=self.exercise_log, grade=18).save)

    def test_nothing_is_logged_twice(self):
        climb = NamedClimb.objects.create(name="Test arete", grade=4)
        for build in [
            lambda: SetLog.objects.create(exercise_log=self.exercise_log, number=1, side="left"),
            lambda: ClimbTally.objects.create(exercise_log=self.exercise_log, grade=4),
            lambda: ClimbAttempt.objects.create(session_log=self.log, named_climb=climb),
        ]:
            build()
            self.assert_refused(build)
        self.assert_refused(
            lambda: self.log.exercise_logs.create(
                planned_exercise=self.planned, exercise=self.exercise, position=2
            )
        )

    def test_deleting_never_reaches_a_log(self):
        climb = NamedClimb.objects.create(name="Test arete", grade=4)
        ClimbAttempt.objects.create(session_log=self.log, named_climb=climb)
        for item in [self.session, self.exercise, climb]:
            with self.subTest(item), self.assertRaises(ProtectedError):
                item.delete()

    def test_removing_a_planned_exercise_keeps_what_was_logged(self):
        SetLog.objects.create(exercise_log=self.exercise_log, number=1, reps=5)
        self.planned.delete()
        self.exercise_log.refresh_from_db()
        self.assertIsNone(self.exercise_log.planned_exercise)
        self.assertEqual(self.exercise_log.sets.get().reps, 5)


class SummaryTests(SimpleTestCase):
    def test_set_in_one_line(self):
        for values, text in [
            ({}, ""),
            ({"reps": 6, "load_kg": 60, "rpe": 8}, "6 reps · 60 kg · RPE 8"),
            ({"reps": 0, "load_kg": 0}, "0 reps · 0 kg"),
            ({"reps": 6, "seconds": 7}, "6 × 7 s"),
            ({"seconds": 720}, "12 min"),
        ]:
            with self.subTest(values):
                self.assertEqual(SetLog(**values).summary.replace("\N{NO-BREAK SPACE}", " "), text)
