from datetime import date, timedelta

from django.db.models import Count, Prefetch, QuerySet

from .models import PlannedExercise, Program, Section, Week


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def main_program(today: date) -> Program | None:
    """The current program, or else the next one, or else the latest."""
    programs = Program.objects.all()
    return (
        programs.filter(mesocycles__weeks__start_date=monday_of(today)).first()
        or programs.filter(start_date__gt=today).order_by("start_date").first()
        or programs.first()
    )


def mesocycles_with_weeks(program: Program) -> QuerySet:
    # Counting drops the default order.
    weeks = Week.objects.annotate(session_count=Count("sessions")).order_by("start_date")
    return program.mesocycles.prefetch_related(Prefetch("weeks", weeks))


def sections_with_exercises(session_id: int) -> QuerySet[Section]:
    exercises = PlannedExercise.objects.select_related("exercise")
    return Section.objects.filter(session=session_id).prefetch_related(
        Prefetch("exercises", exercises)
    )
