from django import forms

from core.forms import FormMixin
from library.models import Exercise
from planning.models import RANGES, PlannedExercise

from .models import (
    COUNT_RANGE,
    SET_FIELDS,
    SET_RANGES,
    TRIES_RANGE,
    ClimbAttempt,
    ClimbTally,
    ExerciseLog,
    NamedClimb,
    SessionLog,
    SetLog,
)

SET_UNITS = {"seconds": " s", "load_kg": " kg"}


def range_errors(limits, unit=""):
    message = f"Enter {limits[0]} to {limits[1]}{unit}."
    return dict.fromkeys(["min_value", "max_value", "invalid", "required"], message)


class CommaDecimalField(forms.DecimalField):
    """Accepts "7,5", which many phone keyboards type."""

    def to_python(self, value):
        return super().to_python(value.replace(",", ".") if isinstance(value, str) else value)


class DoneForm(forms.Form):
    done = forms.TypedChoiceField(
        choices=[("yes", "Done"), ("no", "Not done")], coerce=lambda value: value == "yes"
    )
    keep_closed = forms.BooleanField(required=False)


class SetLogForm(forms.ModelForm):
    class Meta:
        model = SetLog
        fields = list(SET_RANGES)
        field_classes = {"load_kg": CommaDecimalField}

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields = {name: self.fields[name] for name in SET_FIELDS[kind]}
        for name, field in self.fields.items():
            field.error_messages |= range_errors(SET_RANGES[name], SET_UNITS.get(name, ""))


def bound_set_forms(sets, kind, data):
    """A form for each set that was posted. Sets missing from the page stay as they are."""
    bound = [SetLogForm(data, instance=each, prefix=f"set-{each.pk}", kind=kind) for each in sets]
    return [form for form in bound if any(form.add_prefix(name) in data for name in form.fields)]


class TallyForm(forms.Form):
    """The counts of every grade on the page."""

    def __init__(self, data, *, tallies):
        super().__init__(data)
        self.tallies = tallies
        for tally in tallies:
            for name in ClimbTally.COUNTS:
                if f"{name}-{tally.grade}" in data:
                    self.fields[f"{name}-{tally.grade}"] = forms.IntegerField(
                        label=f"V{tally.grade} {name.replace('_', ' ')}",
                        required=False,
                        min_value=COUNT_RANGE[0],
                        max_value=COUNT_RANGE[1],
                        error_messages=range_errors(COUNT_RANGE),
                    )

    def changed_tallies(self):
        changed = []
        for tally in self.tallies:
            for name in ClimbTally.COUNTS:
                count = self.cleaned_data.get(f"{name}-{tally.grade}", getattr(tally, name)) or 0
                if count != getattr(tally, name):
                    setattr(tally, name, count)
                    if tally not in changed:
                        changed.append(tally)
        return changed


class GradeForm(forms.Form):
    grade = forms.TypedChoiceField(choices=PlannedExercise.GRADES, coerce=int)


class ExerciseDetailsForm(forms.ModelForm):
    class Meta:
        model = ExerciseLog
        fields = ["styles", "notes", "grip", "edge_mm"]

    def __init__(self, *args, has_hold, **kwargs):
        super().__init__(*args, **kwargs)
        if has_hold:
            self.fields["edge_mm"].error_messages |= range_errors(RANGES["edge_mm"], " mm")
        else:
            del self.fields["grip"], self.fields["edge_mm"]


class AddExerciseForm(forms.Form):
    exercise = forms.ModelChoiceField(Exercise.objects.filter(is_archived=False))


class SessionLogForm(FormMixin, forms.ModelForm):
    class Meta:
        model = SessionLog
        fields = ["readiness", "rpe", "outcome", "injury_area", "notes"]

    def clean(self):
        cleaned = super().clean()
        # The field is hidden for other outcomes, but may still hold an earlier answer.
        if cleaned.get("outcome") != SessionLog.Outcome.INJURED:
            cleaned["injury_area"] = ""
        return cleaned


class ClimbAttemptForm(forms.ModelForm):
    class Meta:
        model = ClimbAttempt
        fields = ["tries", "sent"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tries"].error_messages |= range_errors(TRIES_RANGE)


class NamedClimbForm(FormMixin, forms.ModelForm):
    class Meta:
        model = NamedClimb
        fields = ["name", "kind", "place", "grade", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        cleaned = super().clean()
        # The field is hidden for other types, but may still hold an earlier answer.
        if cleaned.get("kind") != NamedClimb.Kind.OUTDOORS:
            cleaned["place"] = ""
        return cleaned


class AddClimbForm(forms.Form):
    climb = forms.ModelChoiceField(None)

    def __init__(self, *args, climbs, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["climb"].queryset = climbs
