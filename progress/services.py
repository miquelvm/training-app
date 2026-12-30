from datetime import date

from django.db import transaction

from .forms import ResultForm
from .models import Test, TestResult


@transaction.atomic
def save_results(test: Test, form: ResultForm) -> None:
    """Saves one day of a test, in place of the day that was edited."""
    if form.day:
        delete_results(test, form.day)
    TestResult.objects.bulk_create(
        TestResult(
            test=test,
            date=form.cleaned_data["date"],
            side=side,
            value=value,
            bodyweight_kg=form.cleaned_data["bodyweight_kg"],
            notes=form.cleaned_data["notes"],
        )
        for side, value in form.values().items()
    )


def delete_results(test: Test, day: date) -> None:
    test.results.filter(date=day).delete()
