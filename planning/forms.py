from django import forms

from core.forms import FormMixin

from .models import (
    KIND_FIELDS,
    RANGES,
    Mesocycle,
    PlannedExercise,
    Program,
    Section,
    Session,
    Week,
    format_load,
)
from .queries import unlogged_sessions_on

NOTES = forms.Textarea(attrs={"rows": 3})

# Unit shown in the field, and what one tap on minus or plus changes.
UNITS = {
    "load_kg": "kg",
    "load_left_kg": "kg",
    "work_s": "s",
    "rep_rest_s": "s",
    "set_rest_s": "s",
    "duration_min": "min",
    "edge_mm": "mm",
}
STEPS = {
    "load_kg": "1.25",
    "load_left_kg": "1.25",
    "work_s": "5",
    "rep_rest_s": "5",
    "set_rest_s": "30",
    "duration_min": "5",
    "edge_mm": "5",
}


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class ProgramForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Program
        fields = ["name", "goal", "start_date", "notes"]
        widgets = {"start_date": DateInput(), "notes": NOTES}
        help_texts = {"start_date": "A Monday."}

    def clean_start_date(self):
        start_date = self.cleaned_data["start_date"]
        if start_date.weekday():
            raise forms.ValidationError("Choose a Monday.")
        return start_date


class RepeatProgramForm(ProgramForm):
    class Meta(ProgramForm.Meta):
        fields = ["name", "start_date"]


class MesocycleForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Mesocycle
        fields = ["name", "focus", "notes"]
        widgets = {"notes": NOTES}


class NewMesocycleForm(MesocycleForm):
    week_count = forms.IntegerField(
        label="Weeks",
        min_value=1,
        max_value=26,
        initial=8,
        widget=forms.NumberInput(attrs={"inputmode": "numeric"}),
    )

    field_order = ["name", "focus", "week_count", "notes"]


class RepeatMesocycleForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Mesocycle
        fields = ["name"]


class WeekForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Week
        fields = ["label", "is_deload"]


def day_field(week, initial=None):
    choices = [(day.isoformat(), f"{day:%a} {day.day} {day:%b}") for day in week.days]
    return forms.TypedChoiceField(
        label="Day",
        choices=choices,
        coerce=lambda value: next(day for day in week.days if day.isoformat() == value),
        initial=initial and initial.isoformat(),
    )


class SessionForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Session
        fields = ["title", "kind", "is_high", "notes"]
        widgets = {"notes": NOTES}

    field_order = ["title", "kind", "day", "is_high", "notes"]

    def __init__(self, *args, week=None, day=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Only a new session in a week chooses its day here. Later, it is moved.
        if week:
            self.fields["day"] = day_field(week, day)
            self.order_fields(self.field_order)


class OneOffSessionForm(SessionForm):
    date = forms.DateField(widget=DateInput())

    class Meta(SessionForm.Meta):
        fields = ["title", "kind", "date", "is_high", "notes"]

    field_order = Meta.fields


class MoveSessionForm(FormMixin, forms.Form):
    """Asks what to do with the other sessions, if the chosen day has any."""

    date = forms.DateField(widget=DateInput())

    def __init__(self, *args, session, **kwargs):
        super().__init__(*args, initial={"date": session.date}, **kwargs)
        self.session = session
        self.skipped = []

    def clean(self):
        cleaned = super().clean()
        day = cleaned.get("date")
        if not day or day == self.session.date:
            return cleaned
        others = list(unlogged_sessions_on(day))
        if not others:
            return cleaned

        # The value names the day: after changing the date, an old answer is asked again.
        skip = f"skip-{day.isoformat()}"
        skip_label = f"Skip {others[0]}" if len(others) == 1 else "Skip the others"
        message = "Choose one."
        field = self.fields["others"] = forms.ChoiceField(
            label=f"Also on {day:%a} {day.day} {day:%b}: {', '.join(map(str, others))}",
            choices=[("keep", "Keep both" if len(others) == 1 else "Keep all"), (skip, skip_label)],
            widget=forms.RadioSelect,
            error_messages={"required": message, "invalid_choice": message},
        )
        try:
            if field.clean(self["others"].data) == skip:
                self.skipped = others
        except forms.ValidationError as error:
            self.add_error("others", error)
        return cleaned


class UseReusableForm(FormMixin, forms.Form):
    session = forms.ModelChoiceField(
        Session.objects.filter(is_reusable=True).order_by("title"), empty_label=None
    )

    def __init__(self, *args, week, day=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["day"] = day_field(week, day)


class DuplicateSessionForm(FormMixin, forms.Form):
    date = forms.DateField(widget=DateInput())

    def __init__(self, *args, program, **kwargs):
        super().__init__(*args, **kwargs)
        self.program = program

    def clean_date(self):
        day = self.cleaned_data["date"]
        weeks = Week.objects.filter(mesocycle__program=self.program, start_date__lte=day)
        self.week = weeks.order_by("start_date").last()
        if not self.week or day > self.week.end_date:
            raise forms.ValidationError("Choose a date in this program.")
        return day


class WeekChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, week):
        label = f"Week {week.position}"
        if week.label:
            label += f" · {week.label}"
        return f"{label} · Deload" if week.is_deload else label


class FillWeeksForm(FormMixin, forms.Form):
    weeks = WeekChoiceField(
        None,
        label="Empty weeks",
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Choose a week."},
    )

    def __init__(self, *args, week, **kwargs):
        super().__init__(*args, **kwargs)
        empty_weeks = week.mesocycle.weeks.filter(sessions=None).exclude(pk=week.pk)
        self.fields["weeks"].queryset = empty_weeks
        self.fields["weeks"].initial = [week for week in empty_weeks if not week.is_deload]


class SectionForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Section
        fields = ["name", "rounds", "notes"]
        widgets = {
            "rounds": forms.NumberInput(attrs={"min": 1, "max": 20, "inputmode": "numeric"}),
            "notes": NOTES,
        }


def later_weeks_field(**options):
    return forms.BooleanField(label="Also in later weeks", required=False, **options)


class RemoveExerciseForm(FormMixin, forms.Form):
    in_later_weeks = later_weeks_field()


class PlannedExerciseForm(FormMixin, forms.ModelForm):
    class Meta:
        model = PlannedExercise
        fields = [*RANGES, "grip", "wall", "target_note", "notes"]
        widgets = {"notes": NOTES}
        help_texts = {"target_note": "Ranges or intensity, such as 90–95%."}

    def __init__(self, *args, has_later_weeks, **kwargs):
        super().__init__(*args, **kwargs)
        exercise = self.instance.exercise
        names = [*KIND_FIELDS[exercise.kind], "target_note", "notes"]
        if not exercise.per_hand:
            names = [name for name in names if name != "load_left_kg"]
        self.fields = {name: self.fields[name] for name in names}
        for pair in (("sets", "reps"), ("sets", "problems"), ("grade_min", "grade_max")):
            if set(pair) <= set(names):
                for name in pair:
                    self.fields[name].half_width = True

        if exercise.kind == exercise.Kind.CLIMBING:
            self.fields["sets"].label = "Rounds"
            self.fields["problems"].label = "Problems per round"
            self.fields["set_rest_s"].label = "Rest between rounds"
            self.fields["rep_rest_s"].label = "Rest between efforts"
        if "load_left_kg" in names:
            self.fields["load_kg"].label = "Load per hand"

        for name in names:
            if name not in RANGES or name.startswith("grade"):
                continue
            field = self.fields[name]
            unit = field.unit = UNITS.get(name, "")
            field.widget.attrs["data-step"] = STEPS.get(name, "1")
            if name.startswith("load"):
                if self.initial.get(name) is not None:
                    self.initial[name] = format_load(self.initial[name])
                field.widget.attrs |= {"step": "any", "inputmode": "decimal"}
            else:
                field.widget.attrs["inputmode"] = "numeric"
            lowest, highest = RANGES[name]
            field.widget.attrs |= {"min": lowest, "max": highest}
            message = f"Enter {lowest} to {highest} {unit}".strip() + "."
            field.error_messages |= {"min_value": message, "max_value": message}

        if has_later_weeks:
            help_text = "Keeps values that differ there." if self.instance.pk else ""
            self.fields["in_later_weeks"] = later_weeks_field(help_text=help_text)

    def clean(self):
        cleaned = super().clean()
        lowest, highest = cleaned.get("grade_min"), cleaned.get("grade_max")
        if lowest is not None and highest is not None and lowest > highest:
            self.add_error("grade_max", "Choose the lowest grade or higher.")
        if cleaned.get("load_left_kg") is not None and cleaned.get("load_kg") is None:
            self.add_error("load_kg", "Enter this load too.")
        return cleaned


class MoveForm(forms.Form):
    step = forms.TypedChoiceField(choices=[("-1", "Up"), ("1", "Down")], coerce=int)
