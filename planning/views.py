from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe


@require_safe
def today(request):
    return render(request, "planning/today.html", {"date": timezone.localdate()})


@require_safe
def calendar(request):
    return render(request, "planning/calendar.html")


@require_safe
def plan(request):
    return render(request, "planning/plan.html")
