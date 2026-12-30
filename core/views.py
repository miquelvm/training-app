from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe

from . import services
from .queries import last_download_on


@require_safe
def more(request):
    return render(request, "core/more.html")


@require_safe
def settings(request):
    return render(request, "core/settings.html", {"last_download": last_download_on()})


@require_POST
def download(request):
    data = services.copy_database()
    services.record_download()
    name = f"gradeually-{timezone.localdate():%Y-%m-%d}.sqlite3"
    return HttpResponse(
        data,
        content_type="application/vnd.sqlite3",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
