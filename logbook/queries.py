from dataclasses import dataclass

from django.db.models import Count, Prefetch, Q, QuerySet

from library.models import Exercise
from planning.models import PlannedExercise, Section, Session, format_load
from planning.queries import sections_with_exercises

from .models import (
    SET_FIELDS,
    ClimbAttempt,
    ClimbTally,
    ExerciseLog,
    NamedClimb,
    SetLog,
)

SET_LABELS = {"reps": "Reps", "seconds": "Seconds", "load_kg": "kg", "rpe": "RPE"}
TALLY_LABELS = {"flashes": "Flash", "sends": "Send", "failed_tries": "Fail"}


def set_value(each: SetLog, name: str) -> str:
    value = getattr(each, name)
    if value is None:
        return ""
    return format_load(value) if name == "load_kg" else str(value)


def planned_sets(planned: PlannedExercise) -> list[SetLog]:
    """The sets that "Done" records, not saved. None for climbing or a plan without sets."""
    fields = SET_FIELDS[planned.exercise.kind]
    if not fields or not planned.sets:
        return []
    seconds = planned.work_s or (planned.duration_min and planned.duration_min * 60)
    values = {
        "reps": planned.reps,
        "seconds": seconds,
        "load_kg": planned.load_kg,
        "rpe": planned.target_rpe,
    }
    values = {name: values[name] for name in fields}
    both, left, right = SetLog.Side.BOTH, SetLog.Side.LEFT, SetLog.Side.RIGHT
    left_values = dict(values)
    if planned.load_left_kg is not None:
        left_values["load_kg"] = planned.load_left_kg
    sides = {left: left_values, right: values} if planned.exercise.per_hand else {both: values}
    return [
        SetLog(number=number, side=side, **side_values)
        for number in range(1, planned.sets * planned.section.rounds + 1)
        for side, side_values in sides.items()
    ]


@dataclass
class Entry:
    """One exercise of a session: planned, logged, or both."""

    session: Session
    planned: PlannedExercise | None = None
    log: ExerciseLog | None = None

    @property
    def key(self) -> str:
        """Names the entry in URLs. It stays the same when the log is created."""
        return f"p{self.planned.pk}" if self.planned else f"e{self.log.pk}"

    @property
    def exercise(self) -> Exercise:
        return self.planned.exercise if self.planned else self.log.exercise

    @property
    def is_climbing(self) -> bool:
        return self.exercise.kind == Exercise.Kind.CLIMBING

    @property
    def done(self) -> bool | None:
        return self.log.done if self.log else None

    @property
    def sets(self) -> list[SetLog]:
        return list(self.log.sets.all()) if self.log else []

    @property
    def set_fields(self) -> list[str]:
        return SET_FIELDS[self.exercise.kind]

    @property
    def set_rows(self) -> list[tuple[SetLog, list[dict]]]:
        """Each set with its fields, ready to show. Forms only check what comes back."""
        return [
            (
                each,
                [
                    {
                        "name": f"set-{each.pk}-{name}",
                        "field": name,
                        "label": SET_LABELS[name],
                        "value": set_value(each, name),
                    }
                    for name in self.set_fields
                ],
            )
            for each in self.sets
        ]

    @property
    def set_labels(self) -> list[str]:
        return [SET_LABELS[name] for name in self.set_fields]

    @property
    def can_add_sets(self) -> bool:
        """Planned sets come from "Done". Others are added one by one."""
        if self.is_climbing:
            return False
        return bool(self.done or not (self.planned and self.planned.sets))

    @property
    def tallies(self) -> list[ClimbTally]:
        """One per grade that is planned or logged."""
        if not self.is_climbing:
            return []
        rows = {tally.grade: tally for tally in self.log.tallies.all()} if self.log else {}
        if self.planned:
            limits = [self.planned.grade_min, self.planned.grade_max]
            grades = [grade for grade in limits if grade is not None]
            if grades:
                for grade in range(min(grades), max(grades) + 1):
                    rows.setdefault(grade, ClimbTally(grade=grade))
        return [rows[grade] for grade in sorted(rows)]

    @property
    def tally_rows(self) -> list[tuple[ClimbTally, list[dict]]]:
        return [
            (
                tally,
                [
                    {
                        "name": f"{name}-{tally.grade}",
                        "label": label,
                        "count": getattr(tally, name),
                    }
                    for name, label in TALLY_LABELS.items()
                ],
            )
            for tally in self.tallies
        ]

    @property
    def logged_tallies(self) -> list[ClimbTally]:
        return [tally for tally in self.tallies if not tally.is_empty]

    @property
    def other_grades(self) -> list[int]:
        used = {tally.grade for tally in self.tallies}
        return [grade for grade, _ in PlannedExercise.GRADES if grade not in used]

    @property
    def style_ids(self) -> set[int]:
        return {style.pk for style in self.log.styles.all()} if self.log else set()

    @property
    def has_details(self) -> bool:
        """Whether there is more to show than the row itself."""
        notes = [self.exercise.notes, self.planned and self.planned.notes]
        notes += [self.log and self.log.notes]
        return bool(any(notes) or self.comparison or self.logged_tallies or self.style_ids)

    @property
    def comparison(self) -> list[tuple[str, str, str]]:
        """Label, plan and actual result of each set."""
        plan = {
            (each.number, each.side): each
            for each in (planned_sets(self.planned) if self.planned else [])
        }
        actual = {(each.number, each.side): each for each in self.sets} if self.done else {}
        return [
            (
                (plan.get(key) or actual[key]).label,
                plan[key].summary if key in plan else "",
                actual[key].summary if key in actual else "",
            )
            for key in sorted(plan.keys() | actual.keys())
        ]


def _exercise_logs() -> QuerySet[ExerciseLog]:
    logs = ExerciseLog.objects.select_related("exercise")
    return logs.prefetch_related("sets", "tallies", "styles")


def session_entries(session: Session) -> tuple[list[tuple[Section, list[Entry]]], list[Entry]]:
    """The planned entries by section, and those added while logging."""
    logs = list(_exercise_logs().filter(session_log=session.log)) if session.is_logged else []
    by_plan = {log.planned_exercise_id: log for log in logs}
    sections = []
    for section in sections_with_exercises(session.pk):
        entries = [
            Entry(session, planned, by_plan.get(planned.pk)) for planned in section.exercises.all()
        ]
        sections.append((section, entries))
    added = [Entry(session, None, log) for log in logs if not log.planned_exercise_id]
    return sections, added


def find_entry(session: Session, key: str) -> Entry | None:
    """The entry of a URL: "p12" is a planned exercise, "e5" an added one."""
    logs = _exercise_logs().filter(session_log__session=session)
    if key.startswith("e"):
        log = logs.filter(pk=key[1:], planned_exercise=None).first()
        return log and Entry(session, None, log)
    planned = (
        PlannedExercise.objects.select_related("exercise", "section")
        .filter(pk=key[1:], section__session=session)
        .first()
    )
    return planned and Entry(session, planned, logs.filter(planned_exercise=planned).first())


def climb_attempts(session: Session) -> list[ClimbAttempt]:
    if not session.is_logged:
        return []
    return list(session.log.climb_attempts.select_related("named_climb"))


def climbs_to_add(session: Session) -> QuerySet[NamedClimb]:
    return NamedClimb.objects.exclude(attempts__session_log__session=session)


def climbs_with_totals() -> QuerySet[NamedClimb]:
    sent = Count("attempts", filter=Q(attempts__sent=True))
    return NamedClimb.objects.annotate(session_count=Count("attempts"), sent_count=sent).order_by(
        "name"
    )


def climb_with_history(climb_id: int) -> QuerySet[NamedClimb]:
    attempts = ClimbAttempt.objects.select_related("session_log__session").order_by(
        "-session_log__session__date", "-pk"
    )
    return NamedClimb.objects.filter(pk=climb_id).prefetch_related(Prefetch("attempts", attempts))
