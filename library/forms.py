from django import forms

from .models import Exercise


class ExerciseForm(forms.ModelForm):
    class Meta:
        model = Exercise
        fields = ["name", "kind", "category", "per_hand", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, label_suffix="", **kwargs)

    def clean_name(self):
        name = self.cleaned_data["name"]
        # The database constraint would report this above the form, not beside the field.
        if Exercise.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This name is already used.")
        return name

    def clean(self):
        cleaned = super().clean()
        # The field is hidden for climbing, but may still hold an earlier answer.
        if cleaned.get("kind") == Exercise.Kind.CLIMBING:
            cleaned["per_hand"] = False
        return cleaned

    def full_clean(self):
        super().full_clean()
        first_error = next((name for name in self.fields if name in self.errors), None)
        if first_error:
            self.fields[first_error].widget.attrs["autofocus"] = True
