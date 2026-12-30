from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import (
    Count,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Sum,
    Value,
    Window,
)
from django.db.models.functions import Coalesce, RowNumber

from logbook.models import ClimbAttempt, ClimbTally, SetLog
from planning.models import Mesocycle, PlannedExercise, Program, Week, format_load

from .models import Test, TestResult

BOTH, LEFT, RIGHT = SetLog.Side.BOTH, SetLog.Side.LEFT, SetLog.Side.RIGHT


@dataclass
class Point:
    """One value of a chart, with the text of its table cell."""

    value: Decimal
    text: str
    details: list[str] = field(default_factory=list)


@dataclass
class History:
    """Points by day and side, oldest first."""

    sides: list[str]
    days: dict[date, dict[str, Point]]

    @property
    def rows(self) -> list[tuple[date, list[Point | None]]]:
        """Newest first, as read in a table."""
        return [
            (day, [points.get(side) for side in self.sides])
            for day, points in reversed(self.days.items())
        ]


# Tests


def tests_with_latest() -> QuerySet[Test]:
    """Active tests, each with the results of its latest day in `latest`."""
    last_day = TestResult.objects.filter(test=OuterRef("test")).order_by("-date").values("date")[:1]
    latest = TestResult.objects.filter(date=Subquery(last_day)).select_related("test")
    return Test.objects.filter(is_archived=False).prefetch_related(
        Prefetch("results", latest, to_attr="latest")
    )


def _percent(value: Decimal, whole: Decimal | None) -> str:
    return f"{100 * value / whole:.0f}%" if whole else ""


def test_history(test: Test) -> History:
    others = list(test.percent_of.results.all()) if test.percent_of else []
    days = {}
    for result in test.results.all():
        point = Point(result.value, f"{format_load(result.value)} {test.unit}")
        if test.show_bodyweight_percent and result.bodyweight_kg:
            point.details.append(f"{_percent(result.value, result.bodyweight_kg)} of bodyweight")
        earlier = [o for o in others if o.side == result.side and o.date <= result.date]
        if earlier and earlier[-1].value:
            share = _percent(result.value, earlier[-1].value)
            point.details.append(f"{share} of {test.percent_of.name}")
        days.setdefault(result.date, {})[result.side] = point
    return History([LEFT, RIGHT] if test.per_hand else [BOTH], days)


# Sends


@dataclass
class GradeSends:
    grade: int
    flashes: int = 0
    sends: int = 0

    @property
    def total(self) -> int:
        return self.flashes + self.sends


def sends_by_grade(first: date, last: date) -> list[GradeSends]:
    """Sends on these days, hardest grade first, with the empty grades between them."""
    days = (first, last)
    tallied = (
        ClimbTally.objects.filter(
            exercise_log__done=True, exercise_log__session_log__session__date__range=days
        )
        .values_list("grade")
        .annotate(Sum("flashes"), Sum("sends"))
    )
    attempted = (
        ClimbAttempt.objects.filter(sent=True, session_log__session__date__range=days)
        .order_by()
        .values_list("named_climb__grade")
        .annotate(flashes=Count("pk", filter=Q(tries=1)), sends=Count("pk", filter=Q(tries__gt=1)))
    )
    totals: dict[int, GradeSends] = {}
    for grade, flashes, sends in [*tallied, *attempted]:
        row = totals.setdefault(grade, GradeSends(grade))
        row.flashes += flashes
        row.sends += sends
    grades = [grade for grade, row in totals.items() if row.total]
    if not grades:
        return []
    every_grade = range(max(grades), min(grades) - 1, -1)
    return [totals.get(grade) or GradeSends(grade) for grade in every_grade]


def dated_mesocycles() -> list[Mesocycle]:
    """Every mesocycle in order, with its `first_day` and `last_day`."""
    mesocycles = (
        Mesocycle.objects.annotate(
            first_day=Min("weeks__start_date"), last_week=Max("weeks__start_date")
        )
        .filter(first_day__isnull=False)
        .order_by("first_day")
    )
    for mesocycle in mesocycles:
        mesocycle.last_day = mesocycle.last_week + timedelta(days=6)
    return list(mesocycles)


# Load


def _loaded_sets() -> QuerySet[SetLog]:
    """Sets with a load, of exercises that were done. The grip comes from the plan."""
    return SetLog.objects.filter(exercise_log__done=True, load_kg__isnull=False).annotate(
        date=F("exercise_log__session_log__session__date"),
        grip=Coalesce("exercise_log__planned_exercise__grip", Value("")),
    )


def _heaviest(*groups: str, order: list) -> Window:
    """Numbers the sets of each group, starting at the first of `order`, then the heaviest."""
    heaviest = [*order, F("load_kg").desc(), F("reps").desc(nulls_last=True), "pk"]
    return Window(RowNumber(), partition_by=[F(name) for name in groups], order_by=heaviest)


def latest_loads() -> list[SetLog]:
    """The heaviest set of the latest day, for each exercise and grip."""
    rank = _heaviest("exercise_log__exercise", "grip", order=[F("date").desc()])
    sets = _loaded_sets().annotate(rank=rank).filter(rank=1)
    sets = list(sets.select_related("exercise_log__exercise"))
    for each in sets:
        each.grip_label = grip_label(each.grip)
    return sorted(sets, key=lambda s: (s.exercise_log.exercise.name.lower(), s.grip_label))


def grip_label(grip: str) -> str:
    return PlannedExercise.Grip(grip).label if grip else ""


def load_history(exercise_id: int, grip: str) -> History:
    """The heaviest set of each day, per hand if any set was logged per hand."""
    sets = (
        _loaded_sets()
        .filter(exercise_log__exercise=exercise_id, grip=grip)
        .annotate(rank=_heaviest("date", "side", order=[]))
        .filter(rank=1)
        .order_by("date")
    )
    sets = list(sets)
    per_hand = any(each.side != BOTH for each in sets)
    days: dict[date, dict[str, Point]] = {}
    for each in sets:
        point = Point(each.load_kg, each.summary)
        points = days.setdefault(each.date, {})
        # A set with both hands counts for each of them.
        for side in [LEFT, RIGHT] if per_hand and each.side == BOTH else [each.side]:
            if side not in points or points[side].value < point.value:
                points[side] = point
    return History([LEFT, RIGHT] if per_hand else [BOTH], days)


# Sessions


@dataclass
class SessionCounts:
    name: str
    total: int = 0
    completed: int = 0
    skipped: int = 0
    replaced: int = 0

    def add(self, week: Week) -> None:
        self.total += week.total
        self.completed += week.completed
        self.skipped += week.skipped
        self.replaced += week.replaced


def session_counts(program: Program, today: date) -> tuple[list[SessionCounts], str, list]:
    """Counts per mesocycle, then the name and weeks of the current mesocycle.

    A session counts in the week it was planned for. An outdoor replacement counts once, as the
    replaced session.
    """

    def count(**conditions):
        return Count("sessions", filter=Q(sessions__replaces=None, **conditions))

    weeks = (
        Week.objects.filter(mesocycle__program=program)
        .select_related("mesocycle")
        .annotate(
            total=count(),
            completed=count(sessions__log__completed_at__isnull=False),
            skipped=count(sessions__status="skipped"),
            replaced=count(sessions__status="replaced"),
        )
        .order_by("start_date")
    )
    mesocycles: dict[int, SessionCounts] = {}
    by_week: dict[int, list[SessionCounts]] = {}
    current = None
    for week in weeks:
        counts = mesocycles.setdefault(week.mesocycle_id, SessionCounts(week.mesocycle.name))
        counts.add(week)
        week_counts = SessionCounts(str(week))
        week_counts.add(week)
        by_week.setdefault(week.mesocycle_id, []).append(week_counts)
        if week.start_date <= today <= week.end_date:
            current = week.mesocycle
    planned = [counts for counts in mesocycles.values() if counts.total]
    current_weeks = [counts for counts in by_week.get(current and current.pk, []) if counts.total]
    return planned, current.name if current else "", current_weeks
