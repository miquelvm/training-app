from collections.abc import Iterable
from datetime import date, timedelta

from django.db.models import Count, Max, Prefetch, Q, QuerySet

from .models import PlannedExercise, Program, Section, Session, Week

TO_LOG_DAYS = 7


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def week_on(day: date) -> Week | None:
    """The program week that includes the day. `week_total` counts the weeks of its mesocycle."""
    weeks = Week.objects.filter(start_date=monday_of(day)).select_related("mesocycle")
    return weeks.annotate(week_total=Count("mesocycle__weeks")).first()


def by_day(days: Iterable[date], sessions: Iterable[Session]) -> list[tuple[date, list[Session]]]:
    groups = {day: [] for day in days}
    for session in sessions:
        if session.date in groups:
            groups[session.date].append(session)
    return list(groups.items())


def sessions_by_day(first: date, day_count: int) -> list[tuple[date, list[Session]]]:
    """Every dated session, whether it belongs to a program or not."""
    days = [first + timedelta(days=offset) for offset in range(day_count)]
    return by_day(
        days, Session.objects.filter(date__range=(days[0], days[-1])).select_related("log")
    )


def unlogged_sessions_on(day: date) -> QuerySet[Session]:
    """Planned sessions of the day without any log, not even a partial one."""
    return Session.objects.filter(date=day, status=Session.Status.PLANNED, log=None)


def sessions_to_log(today: date) -> QuerySet[Session]:
    """Earlier sessions without a finished log, newest first.

    Without any log, only those of the last days: older ones were probably not done.
    """
    recent = Q(log=None, date__gte=today - timedelta(days=TO_LOG_DAYS))
    unfinished = Q(log__isnull=False, log__completed_at=None)
    sessions = Session.objects.filter(
        recent | unfinished, date__lt=today, is_reusable=False, status=Session.Status.PLANNED
    )
    return sessions.select_related("log").order_by("-date", "position")


def main_program(today: date) -> Program | None:
    """The current program, or else the next one, or else the latest."""
    programs = Program.objects.all()
    return (
        programs.filter(mesocycles__weeks__start_date=monday_of(today)).first()
        or programs.filter(start_date__gt=today).order_by("start_date").first()
        or programs.first()
    )


def next_free_monday(today: date) -> date:
    """The first Monday after every program, today at the earliest."""
    monday = monday_of(today + timedelta(days=6))
    last = Week.objects.aggregate(last=Max("start_date"))["last"]
    return max(monday, last + timedelta(days=7)) if last else monday


def mesocycles_with_weeks(program: Program) -> QuerySet:
    # An outdoor session counts once, together with the one it replaces.
    session_count = Count("sessions", filter=Q(sessions__replaces=None))
    # Counting drops the default order.
    weeks = Week.objects.annotate(session_count=session_count).order_by("start_date")
    return program.mesocycles.prefetch_related(Prefetch("weeks", weeks))


def sections_with_exercises(session_id: int) -> QuerySet[Section]:
    exercises = PlannedExercise.objects.select_related("exercise")
    return Section.objects.filter(session=session_id).prefetch_related(
        Prefetch("exercises", exercises)
    )
