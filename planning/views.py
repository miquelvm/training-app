from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from library.models import Exercise

from . import services
from .forms import (
    DuplicateSessionForm,
    FillWeeksForm,
    MesocycleForm,
    MoveForm,
    NewMesocycleForm,
    PlannedExerciseForm,
    ProgramForm,
    SectionForm,
    SessionForm,
    UseReusableForm,
    WeekForm,
)
from .models import Mesocycle, PlannedExercise, Program, Section, Session, Week
from .queries import main_program, mesocycles_with_weeks, monday_of, sections_with_exercises

form_view = require_http_methods(["GET", "HEAD", "POST"])


def render_form(request, form, title, back, template="planning/form.html", **context):
    """Shows a form page. `back` is the label and URL of the parent screen."""
    context |= {"form": form, "title": title, "back": back}
    return render(request, template, context)


def program_back(program):
    return program.name, reverse("planning:program-detail", args=[program.pk])


def week_back(week):
    return str(week), reverse("planning:week-detail", args=[week.pk])


def session_back(session):
    return session.title, reverse("planning:session-edit", args=[session.pk])


def get_week(pk):
    return get_object_or_404(Week.objects.select_related("mesocycle__program"), pk=pk)


def first_free_day(week):
    used = set(week.sessions.values_list("date", flat=True))
    return next((day for day in week.days if day not in used), week.start_date)


@require_safe
def today(request):
    return render(request, "planning/today.html", {"date": timezone.localdate()})


@require_safe
def calendar(request):
    return render(request, "planning/calendar.html")


# Programs


@require_safe
def program_detail(request, pk=None):
    date = timezone.localdate()
    program = get_object_or_404(Program, pk=pk) if pk else main_program(date)
    context = {"program": program}
    if program:
        mesocycles = list(mesocycles_with_weeks(program))
        weeks = [week for mesocycle in mesocycles for week in mesocycle.weeks.all()]
        current = next((week for week in weeks if week.start_date == monday_of(date)), None)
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


@require_POST
def program_delete(request, pk):
    get_object_or_404(Program, pk=pk).delete()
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


@require_POST
def mesocycle_delete(request, pk):
    mesocycle = get_object_or_404(Mesocycle.objects.select_related("program"), pk=pk)
    services.delete_mesocycle(mesocycle)
    messages.success(request, "Mesocycle deleted.")
    return redirect("planning:program-detail", mesocycle.program_id)


# Weeks


@require_safe
def week_detail(request, pk):
    week = get_week(pk)
    sessions = list(week.sessions.all())
    context = {
        "week": week,
        "week_total": week.mesocycle.weeks.count(),
        "sessions": sessions,
        "days": [(day, [s for s in sessions if s.date == day]) for day in week.days],
        "today": timezone.localdate(),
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


@require_safe
def session_edit(request, pk):
    session = get_object_or_404(Session.objects.select_related("week__mesocycle"), pk=pk)
    context = {"session": session, "sections": sections_with_exercises(pk)}
    return render(request, "planning/session_edit.html", context)


@form_view
def session_details(request, pk):
    session = get_object_or_404(Session.objects.select_related("week"), pk=pk)
    back = session_back(session)
    form = SessionForm(request.POST or None, instance=session, week=session.week, day=session.date)
    if form.is_valid():
        day = form.cleaned_data.get("day")
        if day and day != session.date:
            session.date = day
            session.position = services.next_position(day)
        form.save()
        messages.success(request, "Session saved.")
        return redirect("planning:session-edit", pk)
    template = "planning/session_details.html"
    return render_form(request, form, "Edit session", back, template, session=session)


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
    return redirect("planning:session-edit", pk)


@require_POST
def session_delete(request, pk):
    session = get_object_or_404(Session, pk=pk)
    session.delete()
    messages.success(request, "Session deleted.")
    if session.week_id:
        return redirect("planning:week-detail", session.week_id)
    return redirect("planning:reusable-list")


# Sections and planned exercises


def sections_response(request, session):
    """The reordered sections for HTMX, or the full page without it."""
    if "HX-Request" not in request.headers:
        return redirect("planning:session-edit", session.pk)
    context = {"session": session, "sections": sections_with_exercises(session.pk)}
    return render(request, "planning/_sections.html", context)


@form_view
def section_new(request, session_pk):
    session = get_object_or_404(Session, pk=session_pk)
    position = session.sections.count() + 1
    form = SectionForm(request.POST or None, instance=Section(session=session, position=position))
    if form.is_valid():
        form.save()
        return redirect("planning:session-edit", session_pk)
    return render_form(request, form, "New section", session_back(session))


@form_view
def section_edit(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    form = SectionForm(request.POST or None, instance=section)
    if form.is_valid():
        form.save()
        return redirect("planning:session-edit", section.session_id)
    back = session_back(section.session)
    template = "planning/section_edit.html"
    return render_form(request, form, "Edit section", back, template, section=section)


@require_POST
def section_delete(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    services.delete_section(section)
    messages.success(request, "Section deleted.")
    return redirect("planning:session-edit", section.session_id)


@require_POST
def section_move(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    form = MoveForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    services.move_section(section, form.cleaned_data["step"])
    return sections_response(request, section.session)


@require_safe
def exercise_pick(request, pk):
    section = get_object_or_404(Section.objects.select_related("session"), pk=pk)
    exercises = list(Exercise.objects.filter(is_archived=False))
    groups = [
        (category.label, [e for e in exercises if e.category == category])
        for category in Exercise.Category
    ]
    context = {
        "section": section,
        "groups": [group for group in groups if group[1]],
        "back": session_back(section.session),
    }
    return render(request, "planning/exercise_pick.html", context)


@form_view
def planned_new(request, section_pk, exercise_pk):
    section = get_object_or_404(Section, pk=section_pk)
    exercise = get_object_or_404(Exercise, pk=exercise_pk, is_archived=False)
    planned = PlannedExercise(
        section=section, exercise=exercise, position=section.exercises.count() + 1
    )
    form = PlannedExerciseForm(request.POST or None, instance=planned)
    if form.is_valid():
        form.save()
        return redirect("planning:session-edit", section.session_id)
    back = ("Exercises", reverse("planning:exercise-pick", args=[section_pk]))
    template = "planning/planned_form.html"
    return render_form(request, form, exercise.name, back, template, planned=planned)


@form_view
def planned_edit(request, pk):
    planned = get_object_or_404(
        PlannedExercise.objects.select_related("exercise", "section__session"), pk=pk
    )
    form = PlannedExerciseForm(request.POST or None, instance=planned)
    if form.is_valid():
        form.save()
        return redirect("planning:session-edit", planned.section.session_id)
    back = session_back(planned.section.session)
    template = "planning/planned_form.html"
    return render_form(request, form, planned.exercise.name, back, template, planned=planned)


@require_POST
def planned_delete(request, pk):
    planned = get_object_or_404(PlannedExercise.objects.select_related("section"), pk=pk)
    services.delete_planned_exercise(planned)
    messages.success(request, "Exercise removed.")
    return redirect("planning:session-edit", planned.section.session_id)


@require_POST
def planned_move(request, pk):
    planned = get_object_or_404(PlannedExercise.objects.select_related("section__session"), pk=pk)
    form = MoveForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    services.move_exercise(planned, form.cleaned_data["step"])
    return sections_response(request, planned.section.session)
