from datetime import date
from importlib import import_module

from django.apps import apps
from django.test import TestCase

from planning.tests.helpers import create_exercise, create_section, create_session, plan_exercise

from .helpers import log_session


class CopyGripTests(TestCase):
    def test_existing_logs_get_the_hold_of_their_plan(self):
        session = create_session(date=date(2030, 1, 7))
        hang = create_exercise("Test hang", "hang")
        planned = plan_exercise(create_section(session), hang, grip="pinch", edge_mm=20)
        logs = log_session(session).exercise_logs
        logs.create(exercise=hang, planned_exercise=planned, position=1)
        logs.create(exercise=hang, position=2)

        import_module("logbook.migrations.0003_copy_grip_from_plan").copy_grip(apps, None)
        self.assertEqual(list(logs.values_list("grip", "edge_mm")), [("pinch", 20), ("", None)])
