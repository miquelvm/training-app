from importlib import import_module

from django.apps import apps
from django.db import IntegrityError, transaction
from django.test import TestCase

from library.models import Exercise

preload_migration = import_module("library.migrations.0002_preload_exercises")


class ExerciseConstraintTests(TestCase):
    def test_name_is_unique_ignoring_case(self):
        Exercise.objects.create(name="Test lift", kind="strength", category="pull")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Exercise.objects.create(name="TEST LIFT", kind="strength", category="pull")

    def test_climbing_cannot_be_per_hand(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Exercise.objects.create(
                name="Test climb", kind="climbing", category="power", per_hand=True
            )


class PreloadTests(TestCase):
    def test_list_is_preloaded_with_valid_values(self):
        for exercise in Exercise.objects.all():
            with self.subTest(exercise.name):
                exercise.full_clean()
        self.assertEqual(
            set(Exercise.objects.values_list("category", flat=True)), set(Exercise.Category.values)
        )
        self.assertEqual(
            set(Exercise.objects.values_list("kind", flat=True)), set(Exercise.Kind.values)
        )

    def test_existing_names_are_skipped(self):
        total = Exercise.objects.count()
        Exercise.objects.filter(name="Bench press").update(name="BENCH PRESS", notes="Mine")
        Exercise.objects.filter(name="Deadlift").delete()
        preload_migration.preload(apps, None)
        self.assertEqual(Exercise.objects.count(), total)
        self.assertEqual(Exercise.objects.get(name__iexact="bench press").notes, "Mine")
