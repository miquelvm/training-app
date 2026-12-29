from django.contrib.auth.forms import AuthenticationForm


class LoginForm(AuthenticationForm):
    error_messages = AuthenticationForm.error_messages | {
        "invalid_login": "Wrong username or password."
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, label_suffix="", **kwargs)


class FormMixin:
    """Labels without a colon, and focus on the first field with an error."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, label_suffix="", **kwargs)

    def add_error(self, field, error):
        super().add_error(field, error)
        for form_field in self.fields.values():
            form_field.widget.attrs.pop("autofocus", None)
        first_error = next((name for name in self.fields if name in self.errors), None)
        if first_error:
            self.fields[first_error].widget.attrs["autofocus"] = True
