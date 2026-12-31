from datetime import date

from django.db import transaction

from .forms import ResultForm, TestDayForm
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


@transaction.atomic
def save_test_day(form: TestDayForm, day: date) -> None:
    """Replaces the results of the day, for the tests of the form only."""
    TestResult.objects.filter(test__in=form.tests, date=day).delete()
    TestResult.objects.bulk_create(
        TestResult(
            test=test,
            date=day,
            side=side,
            value=value,
            bodyweight_kg=form.cleaned_data["bodyweight_kg"],
            notes=form.notes(test),
        )
        for test in form.tests
        for side, value in form.values(test).items()
    )


def delete_results(test: Test, day: date) -> None:
    test.results.filter(date=day).delete()
