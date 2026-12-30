from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from .helpers import add_result, create_test


class ConstraintTests(TestCase):
    def assert_refused(self, **values):
        with self.assertRaises(IntegrityError), transaction.atomic():
            add_result(self.test, **{"value": 10} | values)

    def setUp(self):
        self.test = create_test()

    def test_one_result_per_day_and_side(self):
        add_result(self.test, 10, side="left")
        add_result(self.test, 11, side="right")
        self.assert_refused(side="left")

    def test_values_stay_in_range(self):
        for values in [{"value": -1}, {"value": 9999.5}, {"bodyweight_kg": 20}]:
            with self.subTest(values):
                self.assert_refused(**values)

    def test_used_tests_cannot_be_deleted(self):
        create_test("Test endurance", percent_of=self.test)
        with self.assertRaises(ProtectedError):
            self.test.delete()
        other = create_test("Test reach")
        add_result(other, 5)
        with self.assertRaises(ProtectedError):
            other.delete()
