from django import forms

from core.forms import FormMixin

from .models import Exercise


class ExerciseForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Exercise
        fields = ["name", "kind", "category", "per_hand", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Planned fields depend on the type. A disabled field also ignores posted values.
        if self.instance.pk and self.instance.is_used:
            self.fields["kind"].disabled = True
            self.fields["kind"].help_text = "Locked: used in a plan."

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
