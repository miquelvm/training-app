from datetime import date

from library.models import Exercise
from planning import services
from planning.models import Mesocycle, PlannedExercise, Program, Section, Session

MONDAY = date(2030, 1, 7)


def create_program(name="Test cycle", start_date=MONDAY, week_counts=()):
    """week_counts holds the number of weeks of each mesocycle."""
    program = Program.objects.create(name=name, start_date=start_date)
    for number, week_count in enumerate(week_counts, start=1):
        services.add_mesocycle(Mesocycle(program=program, name=f"Block {number}"), week_count)
    return program


def create_exercise(name="Test lift", kind="strength", **extra):
    return Exercise.objects.create(name=name, kind=kind, category="pull", **extra)


def create_session(week=None, day=0, title="Test session", **extra):
    if week:
        extra |= {"week": week, "date": week.days[day]}
    return Session.objects.create(title=title, kind="mixed", **extra)


def create_section(session, name="Main", position=1, **extra):
    return Section.objects.create(session=session, name=name, position=position, **extra)


def plan_exercise(section, exercise, position=1, **extra):
    return PlannedExercise.objects.create(
        section=section, exercise=exercise, position=position, **extra
    )
