from django import forms
from django.utils import timezone

from core.forms import FormMixin
from logbook.forms import CommaDecimalField, range_errors
from planning.forms import DateInput
from planning.models import format_load

from .models import BODYWEIGHT_RANGE, VALUE_RANGE, Test, TestResult

NOTES = forms.Textarea(attrs={"rows": 3})
LOCKED = "Locked: already used."


class TestForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Test
        fields = [
            "name",
            "protocol",
            "unit",
            "grip",
            "per_hand",
            "show_bodyweight_percent",
            "percent_of",
        ]
        widgets = {"protocol": NOTES}
        help_texts = {"unit": "Such as kg, kg/s or reps."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Past results would get another meaning. A disabled field also ignores posted values.
        if self.instance.pk and self.instance.is_used:
            for name in ("unit", "per_hand"):
                self.fields[name].disabled = True
                self.fields[name].help_text = LOCKED
        tests = Test.objects.exclude(pk=self.instance.pk)
        active = tests.filter(is_archived=False)
        self.fields["percent_of"].queryset = active | tests.filter(pk=self.instance.percent_of_id)
        self.fields["percent_of"].empty_label = "None"

    def clean(self):
        cleaned = super().clean()
        other = cleaned.get("percent_of")
        if other and "unit" in cleaned:
            if other.unit.casefold() != cleaned["unit"].casefold():
                self.add_error("percent_of", f"Choose a test in {cleaned['unit']}.")
            elif other.per_hand != cleaned["per_hand"]:
                error = "tests each hand" if cleaned["per_hand"] else "does not test each hand"
                self.add_error("percent_of", f"Choose a test that {error}.")
        return cleaned


def number_field(label, limits, unit, step, **options):
    field = CommaDecimalField(
        label=label,
        min_value=limits[0],
        max_value=limits[1],
        max_digits=6,
        decimal_places=2,
        error_messages=range_errors(limits, f" {unit}")
        | dict.fromkeys(["max_decimal_places", "max_digits"], "Use up to 2 decimals."),
        **options,
    )
    field.unit = unit
    field.widget.attrs |= {"step": "any", "inputmode": "decimal", "data-step": step}
    return field


class ResultForm(FormMixin, forms.Form):
    """One day of a test: a single result, or one for each hand."""

    date = forms.DateField(widget=DateInput())
    bodyweight_kg = number_field("Bodyweight", BODYWEIGHT_RANGE, "kg", "0.5", required=False)
    notes = forms.CharField(widget=NOTES, required=False)

    def __init__(self, *args, test, results=(), **kwargs):
        """`results` are those of the day to edit."""
        self.test = test
        self.day = results[0].date if results else None
        initial = {"date": self.day or timezone.localdate()}
        for result in results:
            initial[f"value_{result.side}"] = format_load(result.value)
            initial["notes"] = result.notes
            if result.bodyweight_kg is not None:
                initial["bodyweight_kg"] = format_load(result.bodyweight_kg)
        super().__init__(*args, initial=initial, **kwargs)
        self.fields["date"].widget.attrs["max"] = timezone.localdate().isoformat()

        side = TestResult.Side
        self.labels = (
            {side.LEFT: "Left", side.RIGHT: "Right"} if test.per_hand else {side.BOTH: "Result"}
        )
        step = "1.25" if test.unit == "kg" else "1"
        for each, label in self.labels.items():
            self.fields[f"value_{each}"] = number_field(
                label, VALUE_RANGE, test.unit, step, required=not test.per_hand
            )
        self.order_fields(["date", *(f"value_{each}" for each in self.labels)])

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date > timezone.localdate():
            raise forms.ValidationError("Choose today or an earlier day.")
        if date != self.day and self.test.results.filter(date=date).exists():
            raise forms.ValidationError("This day already has a result.")
        return date

    def clean(self):
        cleaned = super().clean()
        names = [f"value_{side}" for side in self.labels]
        if not self.errors.keys() & set(names) and not self.values(cleaned):
            self.add_error(names[0], "Enter at least one hand.")
        return cleaned

    def values(self, cleaned=None):
        """Entered values by side."""
        cleaned = self.cleaned_data if cleaned is None else cleaned
        entered = {side: cleaned.get(f"value_{side}") for side in self.labels}
        return {side: value for side, value in entered.items() if value is not None}
