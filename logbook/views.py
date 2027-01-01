from functools import wraps

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from library.models import StyleTag
from library.queries import exercises_by_category
from planning.models import PlannedExercise, Session
from planning.views import calendar_url

from . import queries, services
from .forms import (
    AddClimbForm,
    AddExerciseForm,
    ClimbAttemptForm,
    DoneForm,
    ExerciseDetailsForm,
    GradeForm,
    NamedClimbForm,
    SessionLogForm,
    TallyForm,
    bound_set_forms,
)
from .models import ClimbAttempt, ExerciseLog, NamedClimb, SessionLog

form_view = require_http_methods(["GET", "HEAD", "POST"])


def get_session(pk):
    sessions = Session.objects.select_related("log", "replaces", "replacement")
    return get_object_or_404(sessions, pk=pk, is_reusable=False)


def get_entry(session, key):
    entry = queries.find_entry(session, key)
    if not entry:
        raise Http404
    return entry


def log_url(session, anchor=""):
    return reverse("logbook:session-log", args=[session.pk]) + anchor


def session_back(session):
    if session.date == timezone.localdate():
        return "Today", reverse("planning:today")
    return "Calendar", calendar_url(session.date)


@require_safe
def session_detail(request, pk):
    session = get_session(pk)
    sections, added = queries.session_entries(session)
    context = {
        "session": session,
        "sections": sections,
        "added": added,
        "attempts": queries.climb_attempts(session),
        "can_enter_results": session.kind == Session.Kind.TEST
        and session.status == Session.Status.PLANNED
        and session.date <= timezone.localdate(),
        "back": session_back(session),
    }
    return render(request, "logbook/session_detail.html", context)


# The log


def render_log(request, session, outcome_error="", status=200):
    sections, added = queries.session_entries(session)
    entries = [entry for _, section_entries in sections for entry in section_entries] + added
    attempts = queries.climb_attempts(session)
    has_climbing = any(entry.is_climbing for entry in entries)
    climbing_kinds = (Session.Kind.CLIMBING, Session.Kind.OUTDOOR)
    context = {
        "session": session,
        "sections": sections,
        "added": added,
        "attempts": attempts,
        "style_tags": list(StyleTag.objects.all()) if has_climbing else [],
        "grips": PlannedExercise.Grip.choices,
        "shows_climbs": attempts or has_climbing or session.kind in climbing_kinds,
        "has_unanswered": any(entry.done is None for entry in entries),
        "log": session.log if session.is_logged else SessionLog(session=session),
        "rpe_scale": range(1, 11),
        "outcomes": SessionLog.Outcome.choices,
        "outcome_error": outcome_error,
        "back": (session.title, reverse("logbook:session-detail", args=[session.pk])),
    }
    return render(request, "logbook/session_log.html", context, status=status)


def refuse_page(request, session, error):
    messages.error(request, error.message)
    return redirect("logbook:session-detail", session.pk)


@form_view
def session_log(request, pk):
    """Shows the log. A post finishes it: its values are saved one by one before that."""
    session = get_session(pk)
    if request.method == "POST":
        try:
            services.finish(session)
        except ValidationError as error:
            return render_log(request, session, outcome_error=error.message, status=422)
        messages.success(request, "Log saved.")
        return redirect("logbook:session-detail", pk)
    if session.is_completed:
        return redirect("logbook:session-detail", pk)
    try:
        services.check_can_log(session)
    except ValidationError as error:
        return refuse_page(request, session, error)
    return render_log(request, session)


@require_POST
def log_reopen(request, pk):
    services.reopen(get_session(pk))
    return redirect("logbook:session-log", pk)


@require_POST
def log_delete(request, pk):
    services.delete_log(get_session(pk))
    messages.success(request, "Log deleted.")
    return redirect("logbook:session-detail", pk)


# Changes saved while logging. With HTMX they answer with the changed part of the page.


def not_saved(request, session, key, error, invalid=()):
    if "HX-Request" not in request.headers:
        messages.error(request, error)
        return redirect(log_url(session))
    context = {"key": key, "error": error, "invalid": " ".join(invalid)}
    response = render(request, "logbook/_not_saved.html", context, status=422)
    # Only the message changes. What was typed stays.
    response["HX-Reswap"] = "none"
    return response


def log_change(view):
    """Shows a broken rule beside the part of the log that `view` tried to change."""

    @require_POST
    @wraps(view)
    def wrapped(request, pk, **ids):
        session = get_session(pk)
        try:
            response = view(request, session, **ids)
        except ValidationError as error:
            key = ids.get("key") or (f"climb-{ids['attempt_pk']}" if ids else "session")
            return not_saved(request, session, key, error.message)
        if "HX-Request" not in request.headers and response.status_code < 300:
            return redirect(log_url(session))
        return response

    return wrapped


def form_not_saved(request, session, key, forms):
    """Reports every wrong field of the forms."""
    errors, invalid = [], []
    for form in forms:
        for name, messages_ in form.errors.items():
            invalid.append(form.add_prefix(name))
            errors += messages_
    return not_saved(request, session, key, " ".join(dict.fromkeys(errors)), invalid)


def entry_card(request, session, key, is_open=True):
    entry = get_entry(session, key)
    context = {
        "session": session,
        "entry": entry,
        "is_open": is_open,
        "style_tags": StyleTag.objects.all() if entry.is_climbing else [],
        "grips": PlannedExercise.Grip.choices,
    }
    return render(request, "logbook/_entry_card.html", context)


def entry_saved(request, session, entry, was_done):
    """Nothing to replace, unless entering a value marked the exercise done."""
    if was_done or not entry.done:
        return HttpResponse(status=204)
    return render(request, "logbook/_entry_state.html", {"session": session, "entry": entry})


@log_change
def log_save(request, session):
    services.check_can_log(session)
    form = SessionLogForm(
        request.POST, instance=session.log if session.is_logged else SessionLog(session=session)
    )
    if not form.is_valid():
        return form_not_saved(request, session, "session", [form])
    services.save_log(session, form)
    return HttpResponse(status=204)


@log_change
def log_as_planned(request, session):
    services.log_all_as_planned(session)
    session = get_session(session.pk)
    sections, added = queries.session_entries(session)
    context = {
        "session": session,
        "sections": sections,
        "added": added,
        "style_tags": list(StyleTag.objects.all()),
        "grips": PlannedExercise.Grip.choices,
    }
    return render(request, "logbook/_entries.html", context)


@log_change
def entry_done(request, session, key):
    form = DoneForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    services.answer(get_entry(session, key), form.cleaned_data["done"])
    return entry_card(request, session, key, is_open=not form.cleaned_data["keep_closed"])


@log_change
def entry_sets(request, session, key):
    entry = get_entry(session, key)
    was_done = entry.done
    forms = bound_set_forms(entry.sets, entry.exercise.kind, request.POST)
    if not all([form.is_valid() for form in forms]):
        return form_not_saved(request, session, key, forms)
    services.save_sets(entry, forms)
    return entry_saved(request, session, entry, was_done)


@log_change
def set_add(request, session, key):
    entry = get_entry(session, key)
    if entry.is_climbing:
        raise Http404
    services.add_set(entry)
    return entry_card(request, session, key)


@log_change
def set_remove(request, session, key):
    services.remove_last_set(get_entry(session, key))
    return entry_card(request, session, key)


@log_change
def entry_tally(request, session, key):
    entry = get_entry(session, key)
    was_done = entry.done
    form = TallyForm(request.POST, tallies=entry.tallies)
    if not form.is_valid():
        return form_not_saved(request, session, key, [form])
    services.save_tallies(entry, form.changed_tallies())
    return entry_saved(request, session, entry, was_done)


@log_change
def grade_add(request, session, key):
    entry = get_entry(session, key)
    form = GradeForm(request.POST)
    if not entry.is_climbing or not form.is_valid():
        return HttpResponseBadRequest()
    services.add_grade(entry, form.cleaned_data["grade"])
    return entry_card(request, session, key)


@log_change
def entry_details(request, session, key):
    entry = get_entry(session, key)
    hold = entry.hold
    form = ExerciseDetailsForm(request.POST, instance=ExerciseLog(), has_hold=entry.can_choose_hold)
    if not form.is_valid():
        return form_not_saved(request, session, key, [form])
    services.save_details(entry, **form.cleaned_data)
    if entry.hold == hold:
        return HttpResponse(status=204)
    # Another hold has another last load.
    context = {"entry": get_entry(session, key), "is_update": True}
    return render(request, "logbook/_entry_hold.html", context)


@require_POST
def entry_remove(request, pk, key):
    session = get_session(pk)
    try:
        services.remove_added_exercise(get_entry(session, key))
    except ValidationError as error:
        return refuse_page(request, session, error)
    return redirect("logbook:session-log", pk)


@form_view
def exercise_add(request, pk):
    session = get_session(pk)
    form = AddExerciseForm(request.POST)
    if request.method == "POST" and form.is_valid():
        try:
            log = services.add_exercise(session, form.cleaned_data["exercise"])
        except ValidationError as error:
            return refuse_page(request, session, error)
        return redirect(log_url(session, f"#entry-e{log.pk}"))
    context = {"groups": exercises_by_category(), "back": ("Log", log_url(session))}
    return render(request, "logbook/exercise_add.html", context)


# Named climbs in a log


@form_view
def climb_add(request, pk):
    session = get_session(pk)
    climbs = queries.climbs_to_add(session)
    form = AddClimbForm(request.POST, climbs=climbs)
    if request.method == "POST" and form.is_valid():
        try:
            services.add_climb(session, form.cleaned_data["climb"])
        except ValidationError as error:
            return refuse_page(request, session, error)
        return redirect(log_url(session, "#climbs"))
    context = {"session": session, "climbs": climbs, "back": ("Log", log_url(session))}
    return render(request, "logbook/climb_add.html", context)


@form_view
def climb_add_new(request, pk):
    session = get_session(pk)
    form = NamedClimbForm(request.POST or None)
    if form.is_valid():
        try:
            services.add_climb(session, form.save(commit=False))
        except ValidationError as error:
            return refuse_page(request, session, error)
        return redirect(log_url(session, "#climbs"))
    return render_climb_form(request, form, "New climb", ("Log", log_url(session)))


def get_attempt(session, attempt_pk):
    attempt = get_object_or_404(ClimbAttempt, pk=attempt_pk, session_log__session=session)
    services.open_log(session)
    return attempt


@log_change
def attempt_save(request, session, attempt_pk):
    form = ClimbAttemptForm(request.POST, instance=get_attempt(session, attempt_pk))
    if not form.is_valid():
        return form_not_saved(request, session, f"climb-{attempt_pk}", [form])
    if form.has_changed():
        form.save()
    return HttpResponse(status=204)


@require_POST
def attempt_remove(request, pk, attempt_pk):
    session = get_session(pk)
    try:
        get_attempt(session, attempt_pk).delete()
    except ValidationError as error:
        return refuse_page(request, session, error)
    return redirect(log_url(session, "#climbs"))


# Climbs


def render_climb_form(request, form, title, back, **context):
    context |= {"form": form, "title": title, "back": back}
    return render(request, "logbook/climb_form.html", context)


@require_safe
def climb_list(request):
    return render(request, "logbook/climb_list.html", {"climbs": queries.climbs_with_totals()})


@require_safe
def climb_detail(request, pk):
    climb = get_object_or_404(queries.climb_with_history(pk))
    return render(request, "logbook/climb_detail.html", {"climb": climb})


@form_view
def climb_new(request):
    form = NamedClimbForm(request.POST or None)
    if form.is_valid():
        return redirect(form.save())
    return render_climb_form(request, form, "New climb", ("Climbs", reverse("logbook:climb-list")))


@form_view
def climb_edit(request, pk):
    climb = get_object_or_404(NamedClimb, pk=pk)
    back = climb.name, climb.get_absolute_url()
    form = NamedClimbForm(request.POST or None, instance=climb)
    if form.is_valid():
        messages.success(request, "Climb saved.")
        return redirect(form.save())
    return render_climb_form(request, form, "Edit climb", back, climb=climb)


@require_POST
def climb_delete(request, pk):
    climb = get_object_or_404(NamedClimb, pk=pk)
    try:
        climb.delete()
    except ProtectedError:
        messages.error(request, "Used in a log. It cannot be deleted.")
        return redirect("logbook:climb-edit", pk)
    messages.success(request, "Climb deleted.")
    return redirect("logbook:climb-list")
