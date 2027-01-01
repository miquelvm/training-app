from datetime import date

from library.models import Exercise
from logbook.tests.helpers import log_session
from planning.tests.helpers import create_session
from progress.models import Test

DAY = date(2025, 3, 3)


def create_test(name="Test pull", unit="kg", **extra):
    return Test.objects.create(name=name, unit=unit, **extra)


def add_result(test, value, day=DAY, side="both", **extra):
    return test.results.create(date=day, side=side, value=value, **extra)


def log_exercise(day=DAY, name="Test lift", kind="strength", done=True, planned=None, log=None):
    """A done exercise in the log of a one-off session, or in the given log."""
    exercise = planned.exercise if planned else Exercise.objects.filter(name=name).first()
    exercise = exercise or Exercise.objects.create(name=name, kind=kind, category="pull")
    log = log or log_session(planned.section.session if planned else create_session(date=day))
    hold = {"grip": planned.grip, "edge_mm": planned.edge_mm} if planned else {}
    return log.exercise_logs.create(
        exercise=exercise, planned_exercise=planned, position=1, done=done, **hold
    )
