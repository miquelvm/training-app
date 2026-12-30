from django.db import IntegrityError
from django.test import TestCase

from core.models import AppState


class AppStateTests(TestCase):
    def test_only_one_row_is_accepted(self):
        AppState.objects.create(pk=1)
        with self.assertRaises(IntegrityError):
            AppState.objects.create(pk=2)
