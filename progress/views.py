from datetime import timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from library.models import Exercise
from planning.models import Program, Session, format_hold
from planning.queries import main_program, monday_of, week_on
from planning.views import day_from_url, render_form, session_back

from . import queries, services
from .forms import HoldForm, NotesForm, ResultForm, TestDayForm, TestForm
from .models import Test

NOTES_PER_PAGE = 30

form_view = require_http_methods(["GET", "HEAD", "POST"])


@require_safe
def index(request):
    return render(request, "progress/index.html")


# Charts. Each has a table with the same values.

SIDE_LABELS = {"both": "", "left": "Left", "right": "Right"}


def history_context(history, unit):
    # The right hand is always the first series.
    sides = sorted(history.sides, reverse=True)
    series = [
        {
            "label": SIDE_LABELS[side],
            "points": [
                {
                    "date": day.isoformat(),
                    "value": float(points[side].value),
                    "text": points[side].text,
                }
                for day, points in history.days.items()
                if side in points
            ],
        }
        for side in sides
    ]
    latest_day, latest = next(iter(history.rows), (None, []))
    labels = [SIDE_LABELS[side] for side in history.sides]
    has_chart = len(history.days) > 1
    return {
        "rows": history.rows,
        "columns": [label or unit for label in labels],
        "latest_day": latest_day,
        "latest": [(label, point) for label, point in zip(labels, latest, strict=False) if point],
        "chart": {"type": "line", "series": series} if has_chart else None,
        "has_chart": has_chart,
        "legend": [each["label"] for each in series] if len(series) > 1 else [],
    }


# Tests


@require_safe
def test_progress(request):
    return render(request, "progress/test_progress.html", {"tests": queries.tests_with_latest()})


@require_safe
def test_detail(request, pk):
    test = get_object_or_404(Test.objects.select_related("percent_of"), pk=pk)
    context = {"test": test} | history_context(queries.test_history(test), test.unit)
    return render(request, "progress/test_detail.html", context)


def test_back(test):
    return test.name, reverse("progress:test-detail", args=[test.pk])


@form_view
def result_edit(request, pk, day=None):
    test = get_object_or_404(Test, pk=pk)
    results = list(test.results.filter(date=day_from_url(day, None))) if day else []
    if day and not results:
        raise Http404
    form = ResultForm(request.POST or None, test=test, results=results)
    if form.is_valid():
        services.save_results(test, form)
        messages.success(request, "Result saved.")
        return redirect("progress:test-detail", pk)
    title = "Edit result" if day else "Add result"
    context = {"template": "progress/result_form.html", "test": test, "day": form.day}
    return render_form(request, form, title, test_back(test), **context)


@require_POST
def result_delete(request, pk, day):
    test = get_object_or_404(Test, pk=pk)
    services.delete_results(test, day_from_url(day, None))
    messages.success(request, "Result deleted.")
    return redirect("progress:test-detail", pk)


@form_view
def test_day(request, day):
    """All results of one day, opened from its test session."""
    day = day_from_url(day, None)
    if day > timezone.localdate():
        raise Http404
    sessions = Session.objects.filter(is_reusable=False, kind=Session.Kind.TEST, date=day)
    session = sessions.first()
    back = session_back(session) if session else ("Tests", reverse("progress:test-progress"))
    form = TestDayForm(request.POST or None, tests=queries.tests_with_results_on(day))
    if form.is_valid():
        services.save_test_day(form, day)
        messages.success(request, "Results saved.")
        return redirect(back[1])
    template = "progress/test_day.html"
    return render_form(request, form, "Test results", back, template, day=day)


@require_safe
def test_list(request, archived=False):
    context = {"tests": Test.objects.filter(is_archived=archived), "archived": archived}
    return render(request, "progress/test_list.html", context)


@form_view
def test_edit(request, pk=None):
    test = get_object_or_404(Test, pk=pk) if pk else None
    form = TestForm(request.POST or None, instance=test)
    if form.is_valid():
        form.save()
        messages.success(request, "Test saved.")
        return redirect("progress:test-list")
    is_archived = test and test.is_archived
    back = (
        ("Archived", reverse("progress:test-archived"))
        if is_archived
        else ("Tests", reverse("progress:test-list"))
    )
    title = "Edit test" if test else "New test"
    return render_form(request, form, title, back, template="progress/test_form.html", test=test)


@require_POST
def test_set_archived(request, pk, archived):
    test = get_object_or_404(Test, pk=pk)
    test.is_archived = archived
    test.save(update_fields=["is_archived"])
    messages.success(request, "Test archived." if archived else "Test restored.")
    return redirect("progress:test-list")


@require_POST
def test_delete(request, pk):
    test = get_object_or_404(Test, pk=pk)
    try:
        test.delete()
    except ProtectedError:
        messages.error(request, "Already used. Archive it instead.")
        return redirect("progress:test-edit", pk)
    messages.success(request, "Test deleted.")
    return redirect("progress:test-list")


# Sends


def grade_chart(rows, **counts):
    """One bar per grade. `counts` has the values of each label, in the order of the rows."""
    if len(rows) < 2 or not any(any(values) for values in counts.values()):
        return None
    grades = [f"V{row.grade}" for row in rows]
    bars = [
        {"label": grade, "counts": values}
        for grade, *values in zip(grades, *counts.values(), strict=True)
    ]
    return {"type": "bar", "labels": list(counts), "bars": bars}


def grades_context(first, last):
    rows = queries.sends_by_grade(first, last)
    sends = grade_chart(rows, Flash=[r.flashes for r in rows], Send=[r.sends for r in rows])
    fails = grade_chart(rows, Fail=[r.fails for r in rows])
    return {
        "rows": rows,
        "first": first,
        "last": last,
        "sends_chart": sends,
        "fails_chart": fails,
        "has_chart": bool(sends or fails),
    }


@require_safe
def grades_week(request):
    monday = monday_of(day_from_url(request.GET.get("week"), timezone.localdate()))
    try:
        previous, following = monday - timedelta(days=7), monday + timedelta(days=7)
    except OverflowError:
        raise Http404 from None
    context = grades_context(monday, monday + timedelta(days=6))
    context |= {"previous": previous, "next": following, "week": week_on(monday)}
    return render(request, "progress/grades_week.html", context)


def neighbors(items, item):
    """The items before and after, or None at either end."""
    index = items.index(item)
    return {
        "previous": items[index - 1] if index else None,
        "next": items[index + 1] if index + 1 < len(items) else None,
    }


def mesocycle_context(pk, today):
    """The mesocycle asked for, or else the latest one started, with its neighbors."""
    mesocycles = queries.dated_mesocycles()
    if pk:
        mesocycle = next((each for each in mesocycles if each.pk == pk), None)
        if not mesocycle:
            raise Http404
    else:
        started = [each for each in mesocycles if each.first_day <= today]
        mesocycle = (started[-1:] or mesocycles[:1] or [None])[0]
    if not mesocycle:
        return {"mesocycle": None}
    return {"mesocycle": mesocycle} | neighbors(mesocycles, mesocycle)


@require_safe
def grades_mesocycle(request, pk=None):
    today = timezone.localdate()
    context = mesocycle_context(pk, today)
    if mesocycle := context["mesocycle"]:
        context |= grades_context(mesocycle.first_day, mesocycle.last_day)
        # Where "Week" starts from.
        is_current = mesocycle.first_day <= today <= mesocycle.last_day
        context["week_day"] = today if is_current else mesocycle.first_day
    return render(request, "progress/grades_mesocycle.html", context)


# Trends


def average_chart(averages, name, limits, step):
    points = [
        {
            "date": each.week.start_date.isoformat(),
            "value": round(value, 1),
            "text": f"{each.week}: {value:.1f}",
        }
        for each in averages
        if (value := getattr(each, name)) is not None
    ]
    series = [{"label": "", "points": points}]
    chart = {"type": "line", "series": series, "range": limits, "step": step}
    return chart if len(points) > 1 else None


@require_safe
def trends(request, pk=None):
    context = mesocycle_context(pk, timezone.localdate())
    if mesocycle := context["mesocycle"]:
        averages = queries.week_averages(mesocycle)
        styles, climbing_count = queries.style_counts(mesocycle.first_day, mesocycle.last_day)
        readiness = average_chart(averages, "readiness", [1, 5], step=1)
        rpe = average_chart(averages, "rpe", [1, 10], step=3)
        context |= {
            "averages": averages,
            "readiness_chart": readiness,
            "rpe_chart": rpe,
            "has_chart": bool(readiness or rpe),
            "styles": styles,
            "climbing_count": climbing_count,
        }
    return render(request, "progress/trends.html", context)


# Load


@require_safe
def load_list(request):
    return render(request, "progress/load_list.html", {"loads": queries.latest_loads()})


@require_safe
def load_detail(request, pk):
    exercise = get_object_or_404(Exercise, pk=pk)
    form = HoldForm(request.GET)
    if not form.is_valid():
        raise Http404
    context = {"exercise": exercise, "hold": format_hold(**form.cleaned_data)}
    context |= history_context(queries.load_history(pk, **form.cleaned_data), "Set")
    return render(request, "progress/load_detail.html", context)


# Sessions


@require_safe
def session_counts(request, pk=None):
    today = timezone.localdate()
    programs = list(Program.objects.order_by("start_date"))
    program = get_object_or_404(Program, pk=pk) if pk else main_program(today)
    context = {"program": program}
    if program:
        mesocycles, current, weeks = queries.session_counts(program, today)
        groups = [("Mesocycles", mesocycles), (current, weeks)]
        context["groups"] = [group for group in groups if group[1]]
        context |= neighbors(programs, program)
    return render(request, "progress/session_counts.html", context)


# Notes


@require_safe
def notes(request):
    form = NotesForm(request.GET)
    page, found = None, []
    if form.is_valid():
        search = queries.NoteSearch(form.cleaned_data["q"].split(), form.cleaned_data["outcome"])
        page = Paginator(search.keys(), NOTES_PER_PAGE).get_page(request.GET.get("page"))
        found = search.load(page.object_list)
    context = {"form": form, "page": page, "found": found, "is_filtered": form.has_changed()}
    return render(request, "progress/notes.html", context)
