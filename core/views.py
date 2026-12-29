from django.shortcuts import render
from django.views.decorators.http import require_safe


@require_safe
def more(request):
    return render(request, "core/more.html")


@require_safe
def settings(request):
    return render(request, "core/settings.html")
