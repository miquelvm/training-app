from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .forms import ExerciseForm
from .models import Exercise


@require_safe
def exercise_list(request, archived=False):
    exercises = Exercise.objects.filter(is_archived=archived)
    groups = [
        (category.label, [e for e in exercises if e.category == category])
        for category in Exercise.Category
    ]
    context = {"groups": [group for group in groups if group[1]], "archived": archived}
    return render(request, "library/exercise_list.html", context)


@require_http_methods(["GET", "HEAD", "POST"])
def exercise_edit(request, pk=None):
    exercise = get_object_or_404(Exercise, pk=pk) if pk else None
    form = ExerciseForm(request.POST or None, instance=exercise)
    if form.is_valid():
        form.save()
        messages.success(request, "Exercise saved.")
        return redirect("library:exercise-list")
    return render(request, "library/exercise_form.html", {"form": form, "exercise": exercise})


@require_POST
def exercise_set_archived(request, pk, archived):
    exercise = get_object_or_404(Exercise, pk=pk)
    exercise.is_archived = archived
    exercise.save(update_fields=["is_archived"])
    messages.success(request, "Exercise archived." if archived else "Exercise restored.")
    return redirect("library:exercise-list")


@require_POST
def exercise_delete(request, pk):
    exercise = get_object_or_404(Exercise, pk=pk)
    try:
        exercise.delete()
    except ProtectedError:
        messages.error(request, "Used in a plan. Archive it instead.")
        return redirect("library:exercise-edit", pk)
    messages.success(request, "Exercise deleted.")
    return redirect("library:exercise-list")
