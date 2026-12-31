from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import (
    BooleanField,
    Count,
    ExpressionWrapper,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Sum,
    Window,
)
from django.db.models.functions import RowNumber

from library.models import Exercise, StyleTag
from logbook.models import ClimbAttempt, ClimbTally, ExerciseLog, SessionLog, SetLog
from logbook.queries import loaded_sets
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


def tests_with_results_on(day: date) -> QuerySet[Test]:
    """Active tests, each with the results of the day in `day_results`."""
    results = TestResult.objects.filter(date=day)
    return Test.objects.filter(is_archived=False).prefetch_related(
        Prefetch("results", results, to_attr="day_results")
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
class GradeCounts:
    grade: int
    flashes: int = 0
    sends: int = 0
    fails: int = 0


def sends_by_grade(first: date, last: date) -> list[GradeCounts]:
    """Sends and failed tries on these days, hardest grade first, without gaps."""
    days = (first, last)
    tallied = (
        ClimbTally.objects.filter(
            exercise_log__done=True, exercise_log__session_log__session__date__range=days
        )
        .values_list("grade")
        .annotate(Sum("flashes"), Sum("sends"), Sum("failed_tries"))
    )
    attempted = (
        ClimbAttempt.objects.filter(session_log__session__date__range=days)
        .order_by()
        .values_list("named_climb__grade")
        .annotate(
            flashes=Count("pk", filter=Q(sent=True, tries=1)),
            sends=Count("pk", filter=Q(sent=True, tries__gt=1)),
            # Every try but the one that sent.
            fails=Sum("tries") - Count("pk", filter=Q(sent=True)),
        )
    )
    totals: dict[int, GradeCounts] = {}
    for grade, flashes, sends, fails in [*tallied, *attempted]:
        row = totals.setdefault(grade, GradeCounts(grade))
        row.flashes += flashes
        row.sends += sends
        row.fails += fails
    grades = [grade for grade, row in totals.items() if row.flashes or row.sends or row.fails]
    if not grades:
        return []
    every_grade = range(max(grades), min(grades) - 1, -1)
    return [totals.get(grade) or GradeCounts(grade) for grade in every_grade]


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


# Trends


@dataclass
class WeekAverages:
    week: Week
    readiness: float | None
    rpe: float | None


def _average(values: list[int | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def week_averages(mesocycle: Mesocycle) -> list[WeekAverages]:
    """Average readiness and RPE of each week that has any, by the day of the session."""
    logs = list(
        SessionLog.objects.filter(
            session__date__range=(mesocycle.first_day, mesocycle.last_day)
        ).values_list("session__date", "readiness", "rpe")
    )
    averages = []
    for week in mesocycle.weeks.all():
        of_week = [log for log in logs if week.start_date <= log[0] <= week.end_date]
        readiness = _average([log[1] for log in of_week])
        rpe = _average([log[2] for log in of_week])
        if readiness is not None or rpe is not None:
            averages.append(WeekAverages(week, readiness, rpe))
    return averages


def style_counts(first: date, last: date) -> tuple[QuerySet[StyleTag], int]:
    """Every style with its `session_count`, then the number of sessions with climbing."""
    climbing = ExerciseLog.objects.filter(
        done=True,
        exercise__kind=Exercise.Kind.CLIMBING,
        session_log__session__date__range=(first, last),
    )
    sessions = Count(
        "exercise_logs__session_log", filter=Q(exercise_logs__in=climbing), distinct=True
    )
    styles = StyleTag.objects.annotate(session_count=sessions).order_by("-session_count", "name")
    return styles, climbing.aggregate(total=Count("session_log", distinct=True))["total"]


# Load


def _heaviest(*groups: str, order: list) -> Window:
    """Numbers the sets of each group, starting at the first of `order`, then the heaviest."""
    heaviest = [*order, F("load_kg").desc(), F("reps").desc(nulls_last=True), "pk"]
    return Window(RowNumber(), partition_by=[F(name) for name in groups], order_by=heaviest)


def latest_loads() -> list[SetLog]:
    """The heaviest set of the latest day, for each exercise and grip."""
    rank = _heaviest("exercise_log__exercise", "grip", order=[F("date").desc()])
    sets = loaded_sets().annotate(rank=rank).filter(rank=1)
    sets = list(sets.select_related("exercise_log__exercise"))
    for each in sets:
        each.grip_label = grip_label(each.grip)
    return sorted(sets, key=lambda s: (s.exercise_log.exercise.name.lower(), s.grip_label))


def grip_label(grip: str) -> str:
    return PlannedExercise.Grip(grip).label if grip else ""


def load_history(exercise_id: int, grip: str) -> History:
    """The heaviest set of each day, per hand if any set was logged per hand."""
    sets = (
        loaded_sets()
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


# Notes


@dataclass
class DayNotes:
    """The notes of one session, or of one test on one day."""

    date: date
    title: str
    log: SessionLog | None = None
    test_id: int | None = None
    # Exercise name, empty for the session or test itself, and text.
    notes: list[tuple[str, str]] = field(default_factory=list)


def _contains(words: list[str], *names: str) -> Q:
    """Every word is in at least one of the fields."""
    condition = Q()
    for word in words:
        condition &= Q(*[(f"{name}__icontains", word) for name in names], _connector=Q.OR)
    return condition


class NoteSearch:
    """Finds notes that contain every word, newest first.

    Tests have no outcome, so they are only found without one. Without words, every injured session
    is found, even if it has no note.
    """

    def __init__(self, words: list[str], outcome: str = ""):
        self.exercise_logs = (
            ExerciseLog.objects.exclude(notes="")
            .filter(_contains(words, "notes", "exercise__name"))
            .select_related("exercise")
        )
        has_text = ~Q(notes="") | ~Q(injury_area="")
        own_match = has_text & _contains(words, "notes", "injury_area")
        logs = SessionLog.objects.annotate(
            own_match=ExpressionWrapper(own_match, output_field=BooleanField())
        )
        if outcome:
            logs = logs.filter(outcome=outcome)
        if words or outcome != SessionLog.Outcome.INJURED:
            logs = logs.filter(
                Q(own_match=True) | Q(pk__in=self.exercise_logs.values("session_log"))
            )
        self.logs = logs
        results = TestResult.objects.none() if outcome else TestResult.objects.exclude(notes="")
        self.results = results.filter(_contains(words, "notes", "test__name"))

    def keys(self) -> list[tuple[date, str, int]]:
        """Day, "log" or "test", and id of everything found. Light enough to page through."""
        logs = self.logs.order_by("session__position", "pk").values_list("session__date", "pk")
        tests = (
            self.results.order_by("test__name", "test_id")
            .values_list("date", "test_id", "test__name")
            .distinct()
        )
        keys = [(day, "log", pk) for day, pk in logs]
        keys += [(day, "test", pk) for day, pk, _ in tests]
        # Reversing keeps the order within a day.
        return sorted(keys, key=lambda key: key[0], reverse=True)

    def load(self, keys: list[tuple[date, str, int]]) -> list[DayNotes]:
        found: dict[tuple[date, str, int], DayNotes] = {}
        logs = self.logs.filter(pk__in=[pk for _, kind, pk in keys if kind == "log"])
        logs = logs.select_related("session").prefetch_related(
            Prefetch("exercise_logs", self.exercise_logs, to_attr="found_exercise_logs")
        )
        for log in logs:
            notes = [("", log.notes)] if log.own_match and log.notes else []
            notes += [(each.exercise.name, each.notes) for each in log.found_exercise_logs]
            day = log.session.date
            found[day, "log", log.pk] = DayNotes(day, log.session.title, log=log, notes=notes)
        test_keys = [key for key in keys if key[1] == "test"]
        results = self.results.filter(
            date__in={day for day, _, _ in test_keys}, test__in={pk for _, _, pk in test_keys}
        )
        for result in results.select_related("test"):
            day_notes = found.setdefault(
                (result.date, "test", result.test_id),
                DayNotes(result.date, result.test.name, test_id=result.test_id),
            )
            # Both hands of a day share one note.
            if ("", result.notes) not in day_notes.notes:
                day_notes.notes.append(("", result.notes))
        return [found[key] for key in keys if key in found]
