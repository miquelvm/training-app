from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.utils import timezone

from library.models import Exercise
from planning.models import PlannedExercise, Session

from .forms import SessionLogForm, SetLogForm
from .models import ClimbAttempt, ClimbTally, ExerciseLog, NamedClimb, SessionLog, SetLog
from .queries import Entry, planned_sets, session_entries

# Every change starts with open_log, which refuses a completed log.


def check_can_log(session: Session) -> None:
    if session.is_reusable or session.status != Session.Status.PLANNED:
        raise ValidationError("Only a planned session can be logged.")


def open_log(session: Session) -> SessionLog:
    """The log to write to. The first change creates it, not opening the page."""
    check_can_log(session)
    log, _ = SessionLog.objects.get_or_create(session=session)
    if log.completed_at:
        raise ValidationError("Reopen the log first.")
    return log


def _open_entry(entry: Entry) -> ExerciseLog:
    log = open_log(entry.session)
    if entry.log:
        return entry.log
    entry.log, _ = ExerciseLog.objects.get_or_create(
        session_log=log,
        planned_exercise=entry.planned,
        defaults={
            "exercise": entry.exercise,
            "position": entry.planned.position,
            "grip": entry.planned.grip,
            "edge_mm": entry.planned.edge_mm,
        },
    )
    return entry.log


def _set_done(log: ExerciseLog, done: bool) -> None:
    if log.done is not done:
        log.done = done
        log.save(update_fields=["done"])


def _fill_last_loads(entry: Entry, sets: list[SetLog]) -> None:
    """Only for strength in training. The load of a hang, pull or test may be its result."""
    if entry.exercise.kind != Exercise.Kind.STRENGTH or entry.session.kind == Session.Kind.TEST:
        return
    last = entry.last_sets
    for each in sets:
        if each.load_kg is None and each.side in last:
            each.load_kg = last[each.side].load_kg


def _record_done(entry: Entry) -> None:
    """Copies the planned sets, unless sets were entered already."""
    log = _open_entry(entry)
    _set_done(log, True)
    if entry.planned and not log.sets.exists():
        sets = planned_sets(entry.planned)
        _fill_last_loads(entry, sets)
        for each in sets:
            each.exercise_log = log
        SetLog.objects.bulk_create(sets)


@transaction.atomic
def answer(entry: Entry, done: bool) -> None:
    """Not done keeps the entered values. They do not count, and return with Done."""
    if done:
        _record_done(entry)
    else:
        _set_done(_open_entry(entry), False)


@transaction.atomic
def log_all_as_planned(session: Session) -> None:
    open_log(session)
    sections, added = session_entries(session)
    for entry in [*(entry for _, entries in sections for entry in entries), *added]:
        if entry.done is None:
            _record_done(entry)


@transaction.atomic
def save_sets(entry: Entry, forms: Iterable[SetLogForm]) -> None:
    log = _open_entry(entry)
    changed = [form for form in forms if form.has_changed()]
    for form in changed:
        form.save()
    if changed:
        _set_done(log, True)


@transaction.atomic
def add_set(entry: Entry) -> None:
    """Adds a set like the last one."""
    log = _open_entry(entry)
    _set_done(log, True)
    last = log.sets.last()
    number = last.number + 1 if last else 1
    if last:
        sources = list(log.sets.filter(number=last.number))
    elif entry.exercise.per_hand:
        sources = [SetLog(side=SetLog.Side.LEFT), SetLog(side=SetLog.Side.RIGHT)]
    else:
        sources = [SetLog()]
    SetLog.objects.bulk_create(
        SetLog(
            exercise_log=log,
            number=number,
            side=source.side,
            reps=source.reps,
            seconds=source.seconds,
            load_kg=source.load_kg,
            rpe=source.rpe,
        )
        for source in sources
    )


@transaction.atomic
def remove_last_set(entry: Entry) -> None:
    log = _open_entry(entry)
    last = log.sets.last()
    if last:
        log.sets.filter(number=last.number).delete()


@transaction.atomic
def save_tallies(entry: Entry, tallies: Iterable[ClimbTally]) -> None:
    log = _open_entry(entry)
    tallies = list(tallies)
    for tally in tallies:
        tally.exercise_log = log
        tally.save()
    if tallies:
        _set_done(log, True)


@transaction.atomic
def add_grade(entry: Entry, grade: int) -> None:
    ClimbTally.objects.get_or_create(exercise_log=_open_entry(entry), grade=grade)


@transaction.atomic
def save_details(entry: Entry, styles: Iterable, **values) -> None:
    """`values` holds the notes, and the grip and edge of an added hang."""
    log = _open_entry(entry)
    changed = [name for name, value in values.items() if getattr(log, name) != value]
    for name in changed:
        setattr(log, name, values[name])
    if changed:
        log.save(update_fields=changed)
    log.styles.set(styles)


@transaction.atomic
def add_exercise(session: Session, exercise: Exercise) -> ExerciseLog:
    log = open_log(session)
    last = log.exercise_logs.filter(planned_exercise=None).last()
    return log.exercise_logs.create(exercise=exercise, position=last.position + 1 if last else 1)


@transaction.atomic
def remove_added_exercise(entry: Entry) -> None:
    open_log(entry.session)
    if entry.planned:
        raise ValidationError("Only an added exercise can be removed.")
    entry.log.delete()


# Named climbs


@transaction.atomic
def add_climb(session: Session, climb: NamedClimb) -> ClimbAttempt:
    """Saves a new climb too."""
    log = open_log(session)
    if not climb.pk:
        climb.save()
    attempt, _ = ClimbAttempt.objects.get_or_create(session_log=log, named_climb=climb)
    return attempt


# The whole log


@transaction.atomic
def save_log(session: Session, form: SessionLogForm) -> None:
    if form.has_changed():
        log = open_log(session)
        form.instance.pk = log.pk
        form.instance.save(update_fields=form.fields)


@transaction.atomic
def finish(session: Session) -> None:
    log = getattr(session, "log", None)
    if not log or not log.outcome:
        raise ValidationError("Choose an outcome.")
    check_can_log(session)
    if not log.completed_at:
        # The plan may have been corrected after the exercise was logged.
        plan = PlannedExercise.objects.filter(pk=OuterRef("planned_exercise"))
        log.exercise_logs.exclude(planned_exercise=None).update(
            grip=Subquery(plan.values("grip")), edge_mm=Subquery(plan.values("edge_mm"))
        )
        log.completed_at = timezone.now()
        log.save(update_fields=["completed_at"])


def reopen(session: Session) -> None:
    SessionLog.objects.filter(session=session).update(completed_at=None)


def delete_log(session: Session) -> None:
    SessionLog.objects.filter(session=session).delete()
