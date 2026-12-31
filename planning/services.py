from collections.abc import Iterable
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F, Max

from .models import Mesocycle, PlannedExercise, Program, Section, Session, Week

# Programs and weeks


def check_free_weeks(program: Program, start: date, week_count: int) -> None:
    other = (
        Program.objects.filter(
            mesocycles__weeks__start_date__gte=start,
            mesocycles__weeks__start_date__lt=start + timedelta(weeks=week_count),
        )
        .exclude(pk=program.pk)
        .first()
    )
    if other:
        raise ValidationError(f"Overlaps with {other.name}.")


def program_weeks(program: Program) -> models.QuerySet[Week]:
    return Week.objects.filter(mesocycle__program=program)


def check_no_logs(weeks: models.QuerySet[Week]) -> None:
    logged = weeks.filter(sessions__log__isnull=False).select_related("mesocycle").first()
    if logged:
        raise ValidationError(f"{logged.mesocycle.name}, {logged} has a logged session.")


def _shift_weeks(weeks: models.QuerySet[Week], days: int) -> None:
    check_no_logs(weeks)
    week_ids = list(weeks.values_list("pk", flat=True))
    shift = timedelta(days=days)
    Session.objects.filter(week__in=week_ids).update(date=F("date") + shift)
    Week.objects.filter(pk__in=week_ids).update(start_date=F("start_date") + shift)


@transaction.atomic
def save_program(program: Program) -> None:
    """Saves the program. A new start date moves its weeks and sessions."""
    weeks = program_weeks(program) if program.pk else Week.objects.none()
    check_free_weeks(program, program.start_date, max(weeks.count(), 1))
    if program.pk:
        old_start = Program.objects.values_list("start_date", flat=True).get(pk=program.pk)
        if program.start_date != old_start:
            _shift_weeks(weeks, (program.start_date - old_start).days)
    program.save()


@transaction.atomic
def delete_program(program: Program) -> None:
    check_no_logs(program_weeks(program))
    program.delete()


@transaction.atomic
def add_mesocycle(mesocycle: Mesocycle, week_count: int) -> None:
    """Adds the mesocycle and its weeks at the end of the program."""
    program = mesocycle.program
    start = program.start_date + timedelta(weeks=program_weeks(program).count())
    check_free_weeks(program, start, week_count)
    mesocycle.position = program.mesocycles.count() + 1
    mesocycle.save()
    Week.objects.bulk_create(
        Week(
            mesocycle=mesocycle,
            position=number + 1,
            start_date=start + timedelta(weeks=number),
        )
        for number in range(week_count)
    )


@transaction.atomic
def delete_mesocycle(mesocycle: Mesocycle) -> None:
    check_no_logs(mesocycle.weeks.all())
    program = mesocycle.program
    week_count = mesocycle.weeks.count()
    later = program.mesocycles.filter(position__gt=mesocycle.position)
    _shift_weeks(Week.objects.filter(mesocycle__in=later), -7 * week_count)
    later.update(position=F("position") - 1)
    mesocycle.delete()


def later_weeks(week: Week) -> models.QuerySet[Week]:
    return program_weeks(week.mesocycle.program).filter(start_date__gt=week.start_date)


@transaction.atomic
def add_week_after(week: Week) -> Week:
    program = week.mesocycle.program
    check_free_weeks(program, program.start_date, program_weeks(program).count() + 1)
    _shift_weeks(later_weeks(week), 7)
    week.mesocycle.weeks.filter(position__gt=week.position).update(position=F("position") + 1)
    return Week.objects.create(
        mesocycle=week.mesocycle,
        position=week.position + 1,
        start_date=week.start_date + timedelta(days=7),
    )


@transaction.atomic
def remove_week(week: Week) -> None:
    if week.mesocycle.weeks.count() == 1:
        raise ValidationError("A mesocycle needs a week. Delete the mesocycle instead.")
    check_no_logs(week.mesocycle.weeks.filter(pk=week.pk))
    _shift_weeks(later_weeks(week), -7)
    week.mesocycle.weeks.filter(position__gt=week.position).update(position=F("position") - 1)
    week.delete()


# Sessions


def next_position(day: date) -> int:
    last = Session.objects.filter(date=day).aggregate(last=Max("position"))["last"]
    return (last or 0) + 1


def _clone(instance: models.Model, **changes) -> models.Model:
    """An unsaved copy. Every field is copied, so new fields cannot be forgotten."""
    values = {
        field.attname: getattr(instance, field.attname)
        for field in instance._meta.concrete_fields
        if not field.primary_key
    }
    return type(instance)(**(values | changes))


def _clone_session(session: Session, **changes) -> Session:
    """What happened to the original does not follow the copy."""
    return _clone(session, status=Session.Status.PLANNED, replaces_id=None, **changes)


def _save_copies(copies: list[tuple[Session, Session]]) -> None:
    """Saves (original, copy) pairs together with copies of the sections and exercises."""
    Session.objects.bulk_create(copy for _, copy in copies)
    originals = {original.pk for original, _ in copies}

    sections: dict[int, list[Section]] = {}
    for section in Section.objects.filter(session__in=originals):
        sections.setdefault(section.session_id, []).append(section)
    section_copies = [
        (section, _clone(section, session_id=copy.pk))
        for original, copy in copies
        for section in sections.get(original.pk, [])
    ]
    Section.objects.bulk_create(copy for _, copy in section_copies)

    exercises: dict[int, list[PlannedExercise]] = {}
    for planned in PlannedExercise.objects.filter(section__session__in=originals):
        exercises.setdefault(planned.section_id, []).append(planned)
    PlannedExercise.objects.bulk_create(
        _clone(planned, section_id=copy.pk)
        for section, copy in section_copies
        for planned in exercises.get(section.pk, [])
    )


@transaction.atomic
def copy_session(session: Session, week: Week, day: date) -> Session:
    copy = _clone_session(
        session, week_id=week.pk, date=day, is_reusable=False, position=next_position(day)
    )
    _save_copies([(session, copy)])
    return copy


@transaction.atomic
def save_as_reusable(session: Session) -> Session:
    copy = _clone_session(session, week_id=None, date=None, is_reusable=True, position=1)
    _save_copies([(session, copy)])
    return copy


def _copy_week_sessions(weeks: list[tuple[Week, Week]]) -> None:
    """Copies the sessions of each (source, target) pair of weeks."""
    sessions: dict[int, list[Session]] = {}
    # An outdoor session is a one-time change. The session it replaced is copied.
    for session in Session.objects.filter(
        week__in={source.pk for source, _ in weeks}, replaces=None
    ):
        sessions.setdefault(session.week_id, []).append(session)
    _save_copies(
        [
            (
                session,
                _clone_session(
                    session,
                    week_id=target.pk,
                    # By weekday, because the original may have moved to another week.
                    date=target.start_date + timedelta(days=session.date.weekday()),
                ),
            )
            for source, target in weeks
            for session in sessions.get(source.pk, [])
        ]
    )


@transaction.atomic
def fill_weeks(source: Week, targets: Iterable[Week]) -> None:
    targets = list(targets)
    if any(week.mesocycle_id != source.mesocycle_id for week in targets):
        raise ValidationError("Choose weeks in the same mesocycle.")
    if Session.objects.filter(week__in=targets).exists():
        raise ValidationError("Choose weeks without sessions.")
    _copy_week_sessions([(source, week) for week in targets])


def _save_mesocycle_copies(copies: list[tuple[Mesocycle, Mesocycle]], start: date) -> None:
    """Saves (original, copy) pairs with copies of their weeks and sessions, from `start` on."""
    Mesocycle.objects.bulk_create(copy for _, copy in copies)
    copy_ids = {original.pk: copy.pk for original, copy in copies}
    weeks = Week.objects.filter(mesocycle__in=list(copy_ids)).order_by("start_date")
    week_copies = [
        (
            week,
            _clone(
                week,
                mesocycle_id=copy_ids[week.mesocycle_id],
                start_date=start + timedelta(weeks=number),
            ),
        )
        for number, week in enumerate(weeks)
    ]
    Week.objects.bulk_create(copy for _, copy in week_copies)
    _copy_week_sessions(week_copies)


@transaction.atomic
def repeat_program(program: Program, name: str, start_date: date) -> Program:
    """Copies the whole plan to a new start date. Logs are not copied."""
    copy = _clone(program, name=name, start_date=start_date)
    check_free_weeks(copy, start_date, max(program_weeks(program).count(), 1))
    copy.save()
    mesocycles = [
        (mesocycle, _clone(mesocycle, program_id=copy.pk)) for mesocycle in program.mesocycles.all()
    ]
    _save_mesocycle_copies(mesocycles, start_date)
    return copy


@transaction.atomic
def repeat_mesocycle(mesocycle: Mesocycle, name: str) -> Mesocycle:
    """Copies the mesocycle to the end of its program. Logs are not copied."""
    program = mesocycle.program
    start = program.start_date + timedelta(weeks=program_weeks(program).count())
    check_free_weeks(program, start, mesocycle.weeks.count())
    copy = _clone(mesocycle, name=name, position=program.mesocycles.count() + 1)
    _save_mesocycle_copies([(mesocycle, copy)], start)
    return copy


def move_session(session: Session, day: date) -> None:
    """Changes the date only. The session still belongs to its original week."""
    if session.status != Session.Status.PLANNED:
        raise ValidationError("Only a planned session can be moved.")
    if session.is_completed:
        raise ValidationError("Reopen the log first.")
    if day != session.date:
        session.position = next_position(day)
        session.date = day
        session.save(update_fields=["date", "position"])


def check_not_logged(session: Session) -> None:
    if session.is_logged:
        raise ValidationError("Delete the log first.")


def skip_session(session: Session) -> None:
    check_not_logged(session)
    planned = Session.objects.filter(pk=session.pk, status=Session.Status.PLANNED)
    if not planned.update(status=Session.Status.SKIPPED):
        raise ValidationError("Only a planned session can be skipped.")


@transaction.atomic
def replace_with_outdoor(session: Session) -> Session:
    check_not_logged(session)
    # Checked in the update, so that a double tap cannot replace it twice.
    planned = Session.objects.filter(pk=session.pk, status=Session.Status.PLANNED)
    if not planned.update(status=Session.Status.REPLACED):
        raise ValidationError("Only a planned session can be replaced.")
    return Session.objects.create(
        week_id=session.week_id,
        date=session.date,
        position=next_position(session.date),
        title="Outdoor",
        kind=Session.Kind.OUTDOOR,
        replaces=session,
    )


@transaction.atomic
def delete_session(session: Session) -> None:
    """Deleting an outdoor replacement makes the original planned again."""
    check_not_logged(session)
    Session.objects.filter(pk=session.replaces_id).update(status=Session.Status.PLANNED)
    session.delete()


# Order inside a session


def _renumber(items: list[models.Model]) -> None:
    for position, item in enumerate(items, start=1):
        if item.position != position:
            item.position = position
            item.save(update_fields=["position"])


@transaction.atomic
def move_section(section: Section, step: int) -> None:
    """Moves a section one place: step is -1 for up, 1 for down."""
    sections = list(section.session.sections.all())
    index = sections.index(section)
    target = index + step
    if 0 <= target < len(sections):
        sections.insert(target, sections.pop(index))
        _renumber(sections)


@transaction.atomic
def move_exercise(planned: PlannedExercise, step: int) -> None:
    """Moves one place. Past the edge of its section, it goes to the next section."""
    siblings = list(planned.section.exercises.all())
    index = siblings.index(planned)
    target = index + step
    if 0 <= target < len(siblings):
        siblings.insert(target, siblings.pop(index))
        _renumber(siblings)
        return

    sections = list(planned.section.session.sections.all())
    section_index = sections.index(planned.section) + step
    if not 0 <= section_index < len(sections):
        return
    new_section = sections[section_index]
    new_siblings = list(new_section.exercises.all())
    siblings.remove(planned)
    planned.section = new_section
    planned.save(update_fields=["section"])
    new_siblings.insert(0 if step > 0 else len(new_siblings), planned)
    _renumber(siblings)
    _renumber(new_siblings)


@transaction.atomic
def delete_section(section: Section) -> None:
    session = section.session
    section.delete()
    _renumber(list(session.sections.all()))


@transaction.atomic
def delete_planned_exercise(planned: PlannedExercise) -> None:
    section = planned.section
    planned.delete()
    _renumber(list(section.exercises.all()))
