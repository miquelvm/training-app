from datetime import date, timedelta
from functools import wraps

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from core.queries import download_reminder
from library.models import Exercise
from library.queries import exercises_by_category

from . import services
from .forms import (
    DuplicateSessionForm,
    FillWeeksForm,
    MesocycleForm,
    MoveForm,
    MoveSessionForm,
    NewMesocycleForm,
    OneOffSessionForm,
    PlannedExerciseForm,
    ProgramForm,
    RemoveExerciseForm,
    RepeatMesocycleForm,
    RepeatProgramForm,
    SectionForm,
    SessionForm,
    UseReusableForm,
    WeekForm,
)
from .models import Mesocycle, PlannedExercise, Program, Section, Session, Week
from .queries import (
    by_day,
    main_program,
    mesocycles_with_weeks,
    monday_of,
    next_free_monday,
    sections_with_exercises,
    sessions_by_day,
    sessions_to_log,
    week_on,
)

form_view = require_http_methods(["GET", "HEAD", "POST"])


def render_form(request, form, title, back, template="planning/form.html", **context):
    """Shows a form page. `back` is the label and URL of the parent screen."""
    context |= {"form": form, "title": title, "back": back}
    return render(request, template, context)


def program_back(program):
    return program.name, reverse("planning:program-detail", args=[program.pk])


def week_back(week):
    return str(week), reverse("planning:week-detail", args=[week.pk])


def session_url(session):
    """A dated session has a page of its own. A reusable one is only edited."""
    name = "planning:session-edit" if session.is_reusable else "logbook:session-detail"
    return reverse(name, args=[session.pk])


def editor_back(session):
    return session.title, reverse("planning:session-edit", args=[session.pk])


def edits_plan(lookup="pk", argument="pk"):
    """Refuses if the session is completed. `lookup` leads from Session to the URL's id."""

    def decorator(view):
        @wraps(view)
        def wrapped(request, **ids):
            completed = Session.objects.filter(log__completed_at__isnull=False)
            session = completed.filter(**{lookup: ids[argument]}).first()
            if not session:
                return view(request, **ids)
            messages.error(request, "Reopen the log to edit the plan.")
            if "HX-Request" in request.headers:
                return HttpResponse(headers={"HX-Redirect": session_url(session)})
            return redirect(session_url(session))

        return wrapped

    return decorator


def session_back(session):
    return session.title, session_url(session)


def calendar_url(day):
    return f"{reverse('planning:calendar')}?week={monday_of(day)}"


def get_week(pk):
    return get_object_or_404(Week.objects.select_related("mesocycle__program"), pk=pk)


def first_free_day(week):
    used = set(week.sessions.values_list("date", flat=True))
    return next((day for day in week.days if day not in used), week.start_date)


def day_from_url(text, default):
    if not text:
        return default
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise Http404 from None


@require_safe
def today(request):
    day = timezone.localdate()
    days = sessions_by_day(monday_of(day), 7)
    sessions = dict(days)[day]
    to_log = (s for s in sessions if s.status == Session.Status.PLANNED and not s.is_completed)
    context = {
        "today": day,
        "days": days,
        "sessions": sessions,
        "next_session": next(to_log, None),
        "earlier": sessions_to_log(day),
        "week": week_on(day),
        "download_reminder": download_reminder(day),
    }
    return render(request, "planning/today.html", context)


@require_safe
def calendar(request):
    current = timezone.localdate()
    monday = monday_of(day_from_url(request.GET.get("week"), current))
    try:
        previous, following = monday - timedelta(days=7), monday + timedelta(days=7)
    except OverflowError:
        raise Http404 from None
    context = {
        "today": current,
        "days": sessions_by_day(monday, 7),
        "week": week_on(monday),
        "first": monday,
        "last": monday + timedelta(days=6),
        "previous": previous,
        "next": following,
        # Where "Month" and "Add session" start from.
        "day": current if monday_of(current) == monday else monday,
    }
    return render(request, "planning/calendar.html", context)


@require_safe
def calendar_month(request):
    current = timezone.localdate()
    text = request.GET.get("month")
    first = day_from_url(text and f"{text}-01", current.replace(day=1))
    try:
        previous = (first - timedelta(days=1)).replace(day=1)
        following = (first + timedelta(days=31)).replace(day=1)
        last = following - timedelta(days=1)
        start = monday_of(first)
        days = sessions_by_day(start, (monday_of(last) - start).days + 7)
    except OverflowError:
        raise Http404 from None
    context = {
        "today": current,
        "weeks": [days[index : index + 7] for index in range(0, len(days), 7)],
        "first": first,
        "previous": previous,
        "next": following,
        "day": current if current.replace(day=1) == first else first,
    }
    return render(request, "planning/calendar_month.html", context)


# Programs


@require_safe
def program_detail(request, pk=None):
    current_day = timezone.localdate()
    program = get_object_or_404(Program, pk=pk) if pk else main_program(current_day)
    context = {"program": program}
    if program:
        mesocycles = list(mesocycles_with_weeks(program))
        weeks = [week for mesocycle in mesocycles for week in mesocycle.weeks.all()]
        monday = monday_of(current_day)
        current = next((week for week in weeks if week.start_date == monday), None)
        context |= {
            "mesocycles": mesocycles,
            "current_week": current,
            "week_count": len(weeks),
            "end_date": weeks[-1].end_date if weeks else None,
            "other_programs": Program.objects.exclude(pk=program.pk),
        }
    return render(request, "planning/program_detail.html", context)


@form_view
def program_new(request):
    form = ProgramForm(request.POST or None)
    if form.is_valid():
        try:
            services.save_program(form.instance)
        except ValidationError as error:
            form.add_error("start_date", error)
        else:
            return redirect("planning:program-detail", form.instance.pk)
    return render_form(request, form, "New program", ("Plan", reverse("planning:plan")))


@form_view
def program_edit(request, pk):
    program = get_object_or_404(Program, pk=pk)
    back = program_back(program)
    form = ProgramForm(request.POST or None, instance=program)
    if form.is_valid():
        try:
            services.save_program(form.instance)
        except ValidationError as error:
            form.add_error("start_date", error)
        else:
            messages.success(request, "Program saved.")
            return redirect("planning:program-detail", pk)
    form.fields["start_date"].help_text = "A Monday. Moves every week and session."
    template = "planning/program_edit.html"
    return render_form(request, form, "Edit program", back, template, program=program)


@form_view
def program_repeat(request, pk):
    program = get_object_or_404(Program, pk=pk)
    start_date = next_free_monday(timezone.localdate())
    form = RepeatProgramForm(
        request.POST or None, initial={"name": program.name, "start_date": start_date}
    )
    if form.is_valid():
        try:
            copy = services.repeat_program(program, **form.cleaned_data)
        except ValidationError as error:
            form.add_error("start_date", error)
        else:
            messages.success(request, "Program repeated.")
            return redirect("planning:program-detail", copy.pk)
    return render_form(request, form, "Repeat program", program_back(program), save="Repeat")


@require_POST
def program_delete(request, pk):
    program = get_object_or_404(Program, pk=pk)
    try:
        services.delete_program(program)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect("planning:program-edit", pk)
    messages.success(request, "Program deleted.")
    return redirect("planning:plan")


@form_view
def mesocycle_new(request, program_pk):
    program = get_object_or_404(Program, pk=program_pk)
    form = NewMesocycleForm(request.POST or None, instance=Mesocycle(program=program))
    if form.is_valid():
        try:
            services.add_mesocycle(form.instance, form.cleaned_data["week_count"])
        except ValidationError as error:
            form.add_error("week_count", error)
        else:
            messages.success(request, "Mesocycle added.")
            return redirect("planning:program-detail", program_pk)
    return render_form(request, form, "New mesocycle", program_back(program))


@form_view
def mesocycle_edit(request, pk):
    mesocycle = get_object_or_404(Mesocycle.objects.select_related("program"), pk=pk)
    form = MesocycleForm(request.POST or None, instance=mesocycle)
    if form.is_valid():
        form.save()
        messages.success(request, "Mesocycle saved.")
        return redirect("planning:program-detail", mesocycle.program_id)
    return render_form(
        request,
        form,
        "Edit mesocycle",
        program_back(mesocycle.program),
        "planning/mesocycle_edit.html",
        mesocycle=mesocycle,
    )


@form_view
def mesocycle_repeat(request, pk):
    mesocycle = get_object_or_404(Mesocycle.objects.select_related("program"), pk=pk)
    form = RepeatMesocycleForm(request.POST or None, initial={"name": mesocycle.name})
    if form.is_valid():
        try:
            services.repeat_mesocycle(mesocycle, **form.cleaned_data)
        except ValidationError as error:
            form.add_error("name", error)
        else:
            messages.success(request, "Mesocycle repeated.")
            return redirect("planning:program-detail", mesocycle.program_id)
    back = program_back(mesocycle.program)
    return render_form(request, form, "Repeat mesocycle", back, save="Repeat")


@require_POST
def mesocycle_delete(request, pk):
    mesocycle = get_object_or_404(Mesocycle.objects.select_related("program"), pk=pk)
    try:
        services.delete_mesocycle(mesocycle)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect("planning:mesocycle-edit", pk)
    messages.success(request, "Mesocycle deleted.")
    return redirect("planning:program-detail", mesocycle.program_id)


# Weeks


@require_safe
def week_detail(request, pk):
    week = get_week(pk)
    sessions = list(week.sessions.select_related("log"))
    context = {
        "week": week,
        "week_total": week.mesocycle.weeks.count(),
        "sessions": sessions,
        "days": by_day(week.days, sessions),
        "moved": [s for s in sessions if not week.start_date <= s.date <= week.end_date],
        "today": timezone.localdate(),
        "opens_editor": True,
        "has_reusable": Session.objects.filter(is_reusable=True).exists(),
    }
    return render(request, "planning/week_detail.html", context)


@form_view
def week_edit(request, pk):
    week = get_week(pk)
    form = WeekForm(request.POST or None, instance=week)
    if form.is_valid():
        form.save()
        messages.success(request, "Week saved.")
        return redirect("planning:week-detail", pk)
    template = "planning/week_edit.html"
    later_count = services.later_weeks(week).count()
    return render_form(
        request, form, "Edit week", week_back(week), template, week=week, later_count=later_count
    )


@require_POST
def week_add_after(request, pk):
    week = get_week(pk)
    try:
        new_week = services.add_week_after(week)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect("planning:week-edit", pk)
    messages.success(request, "Week added.")
    return redirect("planning:week-detail", new_week.pk)


@require_POST
def week_remove(request, pk):
    week = get_week(pk)
    try:
        services.remove_week(week)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect("planning:week-edit", pk)
    messages.success(request, "Week removed.")
    return redirect("planning:program-detail", week.mesocycle.program_id)


@form_view
def week_fill(request, pk):
    week = get_week(pk)
    form = FillWeeksForm(request.POST or None, week=week)
    if form.is_valid():
        services.fill_weeks(week, form.cleaned_data["weeks"])
        messages.success(request, "Weeks filled.")
        return redirect("planning:program-detail", week.mesocycle.program_id)
    return render_form(
        request, form, f"Copy {week} to", week_back(week), "planning/week_fill.html", save="Copy"
    )


# Sessions


@require_safe
def reusable_list(request):
    sessions = Session.objects.filter(is_reusable=True).order_by("title")
    return render(request, "planning/reusable_list.html", {"sessions": sessions})


@form_view
def session_new(request, week_pk):
    week = get_week(week_pk)
    form = SessionForm(request.POST or None, week=week, day=first_free_day(week))
    if form.is_valid():
        session = form.save(commit=False)
        session.week = week
        session.date = form.cleaned_data["day"]
        session.position = services.next_position(session.date)
        session.save()
        return redirect("planning:session-edit", session.pk)
    return render_form(request, form, "New session", week_back(week))


@form_view
def session_use(request, week_pk):
    week = get_week(week_pk)
    form = UseReusableForm(request.POST or None, week=week, day=first_free_day(week))
    if form.is_valid():
        data = form.cleaned_data
        copy = services.copy_session(data["session"], week, data["day"])
        return redirect("planning:session-edit", copy.pk)
    return render_form(request, form, "Use reusable session", week_back(week), save="Add")


@form_view
def session_add(request):
    """A one-off session: it has a date but no week, even on a day inside a program."""
    day = day_from_url(request.GET.get("day"), timezone.localdate())
    form = OneOffSessionForm(request.POST or None, initial={"date": day})
    if form.is_valid():
        form.instance.position = services.next_position(form.instance.date)
        session = form.save()
        return redirect("planning:session-edit", session.pk)
    return render_form(request, form, "New session", ("Calendar", calendar_url(day)))


@require_safe
@edits_plan()
def session_edit(request, pk):
    sessions = Session.objects.select_related("week__mesocycle", "replaces", "replacement", "log")
    session = get_object_or_404(sessions, pk=pk)
    if session.week:
        back = week_back(session.week)
    elif session.is_reusable:
        back = "Reusable sessions", reverse("planning:reusable-list")
    else:
        back = "Calendar", calendar_url(session.date)
    context = {"session": session, "sections": sections_with_exercises(pk), "back": back}
    return render(request, "planning/session_edit.html", context)


@form_view
@edits_plan()
def session_details(request, pk):
    session = get_object_or_404(Session, pk=pk)
    form = SessionForm(request.POST or None, instance=session)
    if form.is_valid():
        form.save()
        messages.success(request, "Session saved.")
        return redirect(session_url(session))
    back = session_back(session)
    template = "planning/session_details.html"
    return render_form(request, form, "Edit session", back, template, session=session)


@form_view
def session_move(request, pk):
    session = get_object_or_404(Session, pk=pk, is_reusable=False)
    form = MoveSessionForm(request.POST or None, session=session)
    if form.is_valid():
        try:
            services.move_session(
                session, form.cleaned_data["date"], skip_others=bool(form.skipped)
            )
        except ValidationError as error:
            form.add_error("date", error)
        else:
            skipped = ", ".join(map(str, form.skipped))
            messages.success(
                request, f"Session moved. Skipped: {skipped}." if skipped else "Session moved."
            )
            return redirect(session_url(session))
    return render_form(request, form, "Move session", session_back(session), save="Move")


@require_POST
def session_skip(request, pk):
    session = get_object_or_404(Session, pk=pk, is_reusable=False)
    try:
        services.skip_session(session)
    except ValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, "Session skipped.")
    return redirect(session_url(session))


@require_POST
def session_undo_skip(request, pk):
    session = get_object_or_404(Session, pk=pk)
    skipped = Session.objects.filter(pk=pk, status=Session.Status.SKIPPED)
    if skipped.update(status=Session.Status.PLANNED):
        messages.success(request, "Session planned again.")
    return redirect(session_url(session))


@require_POST
def session_replace(request, pk):
    session = get_object_or_404(Session, pk=pk, is_reusable=False)
    try:
        services.replace_with_outdoor(session)
    except ValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, "Session replaced.")
    return redirect(session_url(session))


@require_POST
def session_undo_replace(request, pk):
    session = get_object_or_404(Session.objects.select_related("replacement"), pk=pk)
    if hasattr(session, "replacement"):
        try:
            services.delete_session(session.replacement)
        except ValidationError:
            messages.error(request, "Delete the log of the outdoor session first.")
        else:
            messages.success(request, "Session planned again.")
    return redirect(session_url(session))


@form_view
def session_duplicate(request, pk):
    session = get_object_or_404(
        Session.objects.select_related("week__mesocycle__program"), pk=pk, week__isnull=False
    )
    program = session.week.mesocycle.program
    form = DuplicateSessionForm(request.POST or None, program=program)
    if form.is_valid():
        copy = services.copy_session(session, form.week, form.cleaned_data["date"])
        messages.success(request, "Session duplicated.")
        return redirect("planning:session-edit", copy.pk)
    return render_form(request, form, "Duplicate session", session_back(session), save="Duplicate")


@require_POST
def session_save_reusable(request, pk):
    session = get_object_or_404(Session, pk=pk, is_reusable=False)
    services.save_as_reusable(session)
    messages.success(request, "Saved as reusable.")
    return redirect(session_url(session))


@require_POST
def session_delete(request, pk):
    session = get_object_or_404(Session, pk=pk)
    try:
        services.delete_session(session)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect(session_url(session))
    messages.success(request, "Session deleted.")
    if session.week_id:
        return redirect("planning:week-detail", session.week_id)
    if session.is_reusable:
        return redirect("planning:reusable-list")
    return redirect(calendar_url(session.date))


# Sections and planned exercises


def sections_response(request, session):
    """The reordered sections for HTMX, or the full page without it."""
    if "HX-Request" not in request.headers:
        return redirect("planning:session-edit", session.pk)
    context = {"session": session, "sections": sections_with_exercises(session.pk)}
    return render(request, "planning/_sections.html", context)


@form_view
@edits_plan("pk", "session_pk")
def section_new(request, session_pk):
    session = get_object_or_404(Session, pk=session_pk)
    position = session.sections.count() + 1
    form = SectionForm(request.POST or None, instance=Section(session=session, position=position))
    if form.is_valid():
        form.save()
        return redirect("planning:session-edit", session_pk)
    return render_form(request, form, "New section", editor_back(session))


@form_view
@edits_plan("sections")
def section_edit(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    form = SectionForm(request.POST or None, instance=section)
    if form.is_valid():
        form.save()
        return redirect("planning:session-edit", section.session_id)
    back = editor_back(section.session)
    template = "planning/section_edit.html"
    return render_form(request, form, "Edit section", back, template, section=section)


@require_POST
@edits_plan("sections")
def section_delete(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    services.delete_section(section)
    messages.success(request, "Section deleted.")
    return redirect("planning:session-edit", section.session_id)


@require_POST
@edits_plan("sections")
def section_move(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    form = MoveForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    services.move_section(section, form.cleaned_data["step"])
    return sections_response(request, section.session)


@require_safe
@edits_plan("sections")
def exercise_pick(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    context = {
        "section": section,
        "groups": exercises_by_category(),
        "back": editor_back(section.session),
    }
    return render(request, "planning/exercise_pick.html", context)


def later_weeks_text(weeks):
    names = ", ".join(str(week) for week in weeks)
    return f"Also in {names}." if weeks else "No later week changed."


@form_view
@edits_plan("sections", "section_pk")
def planned_new(request, section_pk, exercise_pk):
    sections = Section.objects.select_related("session__week")
    section = get_object_or_404(sections, pk=section_pk)
    exercise = get_object_or_404(Exercise, pk=exercise_pk, is_archived=False)
    planned = PlannedExercise(
        section=section, exercise=exercise, position=section.exercises.count() + 1
    )
    has_later_weeks = bool(services.later_sessions(section.session))
    form = PlannedExerciseForm(
        request.POST or None, instance=planned, has_later_weeks=has_later_weeks
    )
    if form.is_valid():
        in_later_weeks = form.cleaned_data.get("in_later_weeks", False)
        weeks = services.add_planned_exercise(planned, in_later_weeks)
        if in_later_weeks:
            messages.success(request, f"Exercise added. {later_weeks_text(weeks)}")
        return redirect("planning:session-edit", section.session_id)
    back = ("Exercises", reverse("planning:exercise-pick", args=[section_pk]))
    template = "planning/planned_form.html"
    return render_form(request, form, exercise.name, back, template, planned=planned)


@form_view
@edits_plan("sections__exercises")
def planned_edit(request, pk):
    planned = get_object_or_404(
        PlannedExercise.objects.select_related("exercise", "section__session__week"), pk=pk
    )
    has_later_weeks = bool(services.later_sessions(planned.section.session))
    form = PlannedExerciseForm(
        request.POST or None, instance=planned, has_later_weeks=has_later_weeks
    )
    if form.is_valid():
        in_later_weeks = form.cleaned_data.get("in_later_weeks", False)
        weeks = services.save_planned_exercise(planned, in_later_weeks)
        if in_later_weeks:
            messages.success(request, f"Exercise saved. {later_weeks_text(weeks)}")
        return redirect("planning:session-edit", planned.section.session_id)
    back = editor_back(planned.section.session)
    context = {"planned": planned}
    if has_later_weeks:
        context["remove_form"] = RemoveExerciseForm(auto_id="remove-%s")
    template = "planning/planned_form.html"
    return render_form(request, form, planned.exercise.name, back, template, **context)


@require_POST
@edits_plan("sections__exercises")
def planned_delete(request, pk):
    planned = get_object_or_404(
        PlannedExercise.objects.select_related("section__session__week"), pk=pk
    )
    form = RemoveExerciseForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    in_later_weeks = form.cleaned_data["in_later_weeks"]
    weeks = services.delete_planned_exercise(planned, in_later_weeks)
    text = "Exercise removed."
    messages.success(request, f"{text} {later_weeks_text(weeks)}" if in_later_weeks else text)
    return redirect("planning:session-edit", planned.section.session_id)


@require_POST
@edits_plan("sections__exercises")
def planned_move(request, pk):
    planned = get_object_or_404(PlannedExercise.objects.select_related("section__session"), pk=pk)
    form = MoveForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    services.move_exercise(planned, form.cleaned_data["step"])
    return sections_response(request, planned.section.session)
