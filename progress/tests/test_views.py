from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from logbook.tests.helpers import log_session
from planning.tests.helpers import create_program, create_session
from progress.models import Test, TestResult

from .helpers import DAY, add_result, create_test, log_exercise


class ProgressTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("climber")

    def setUp(self):
        self.client.force_login(self.user)

    def get(self, name, *args, **query):
        return self.client.get(reverse(f"progress:{name}", args=args), query)

    def post(self, name, /, *args, **data):
        return self.client.post(reverse(f"progress:{name}", args=args), data)


class PageTests(ProgressTestCase):
    def fill(self, count):
        """`count` days of results, loads and sends, and as many programs."""
        other = Test.objects.first() or create_test("Test max", per_hand=True)
        test = Test.objects.filter(percent_of=other).first() or create_test(
            per_hand=True, show_bodyweight_percent=True, percent_of=other
        )
        start = TestResult.objects.filter(test=test, side="left").count()
        for number in range(start, start + count):
            day = DAY + timedelta(days=number)
            for each in (test, other):
                add_result(each, 40 + number, day, "left", bodyweight_kg=70)
                add_result(each, 41 + number, day, "right", bodyweight_kg=70)
            lift = log_exercise(day, f"Test lift {number}")
            lift.sets.create(number=1, load_kg=60)
            log_exercise(day).sets.create(number=1, load_kg=60 + number)
            climb = log_exercise(day, "Test climb", "climbing")
            climb.tallies.create(grade=number % 18, flashes=1)
            monday = DAY + timedelta(days=28 * number)
            program = create_program(f"Cycle {number}", monday, [2, 2])
            for week in program.mesocycles.first().weeks.all():
                log_session(create_session(week))
        return test, program, log_exercise(DAY).exercise

    def pages(self, test, program, exercise):
        return [
            ("index",),
            ("test-progress",),
            ("test-detail", test.pk),
            ("result-new", test.pk),
            ("result-edit", test.pk, DAY.isoformat()),
            ("grades-week",),
            ("grades-mesocycle",),
            ("grades-mesocycle", program.mesocycles.first().pk),
            ("load-list",),
            ("load-detail", exercise.pk),
            ("load-detail", exercise.pk, "half_crimp"),
            ("session-counts",),
            ("session-counts", program.pk),
            ("test-list",),
            ("test-archived",),
            ("test-new",),
            ("test-edit", test.pk),
        ]

    def test_pages_open_in_constant_queries_and_need_login(self):
        def query_counts(pages):
            counts = []
            for page in pages:
                with self.subTest(page), CaptureQueriesContext(connection) as captured:
                    response = self.get(*page)
                self.assertContains(response, 'aria-current="page"', count=1)
                counts.append(len(captured))
            return counts

        before = query_counts(self.pages(*self.fill(2)))
        pages = self.pages(*self.fill(6))
        self.assertEqual(query_counts(pages), before)
        self.assertLessEqual(max(before), 12)
        self.client.logout()
        for page in pages:
            with self.subTest(page):
                self.assertEqual(self.get(*page).status_code, 302)

    def test_empty_pages_say_so(self):
        for page, text in [
            ("test-progress", "No tests."),
            ("test-list", "No tests."),
            ("test-archived", "No archived tests."),
            ("grades-week", "No sends this week."),
            ("grades-mesocycle", "No mesocycles."),
            ("load-list", "No loads logged."),
            ("session-counts", "No program."),
        ]:
            with self.subTest(page):
                self.assertContains(self.get(page), text)
        self.assertContains(self.get("test-detail", create_test().pk), "No results yet.")
        program = create_program(week_counts=[1])
        self.assertContains(self.get("session-counts", program.pk), "No planned sessions.")
        mesocycle = program.mesocycles.get()
        response = self.get("grades-mesocycle", mesocycle.pk)
        self.assertContains(response, "No sends in this mesocycle.")

    def test_unknown_addresses_are_not_found(self):
        test = create_test()
        for page in [
            ("test-detail", 999),
            ("result-edit", test.pk, "2025-01-01"),
            ("result-edit", test.pk, "nonsense"),
            ("grades-mesocycle", 999),
            ("load-detail", 999),
            ("load-detail", log_exercise().exercise_id, "nonsense"),
            ("session-counts", 999),
        ]:
            with self.subTest(page):
                self.assertEqual(self.get(*page).status_code, 404)
        for week in ("nonsense", "0001-01-01", "9999-12-31"):
            with self.subTest(week):
                self.assertEqual(self.get("grades-week", week=week).status_code, 404)

    def test_chart_needs_two_days(self):
        test = create_test()
        add_result(test, 50)
        response = self.get("test-detail", test.pk)
        self.assertNotContains(response, "chart.umd")
        self.assertContains(response, "50 kg")
        add_result(test, 52.5, DAY + timedelta(days=1))
        response = self.get("test-detail", test.pk)
        self.assertContains(response, "chart.umd")
        points = response.context["chart"]["series"][0]["points"]
        self.assertEqual([point["value"] for point in points], [50, 52.5])

    def test_right_hand_is_the_first_series(self):
        test = create_test(per_hand=True)
        for day in (DAY, DAY + timedelta(days=1)):
            add_result(test, 40, day, "left")
            add_result(test, 45, day, "right")
        response = self.get("test-detail", test.pk)
        self.assertEqual(response.context["legend"], ["Right", "Left"])
        self.assertEqual(response.context["columns"], ["Left", "Right"])


class ResultTests(ProgressTestCase):
    def setUp(self):
        super().setUp()
        self.test = create_test()
        self.hands = create_test("Test hands", per_hand=True)

    def results(self, test):
        return list(test.results.values_list("date", "side", "value"))

    def test_past_result_keeps_its_date(self):
        response = self.post(
            "result-new", self.test.pk, date="2019-05-06", value_both="52,5", bodyweight_kg="70"
        )
        self.assertRedirects(response, reverse("progress:test-detail", args=[self.test.pk]))
        result = self.test.results.get()
        self.assertEqual(result.date.isoformat(), "2019-05-06")
        self.assertEqual((result.value, result.bodyweight_kg), (Decimal("52.5"), 70))

    def test_both_hands_are_saved_at_once(self):
        self.post("result-new", self.hands.pk, date=DAY, value_left="40", value_right="42")
        self.assertEqual(self.results(self.hands), [(DAY, "left", 40), (DAY, "right", 42)])

    def test_one_hand_is_enough(self):
        self.post("result-new", self.hands.pk, date=DAY, value_right="42")
        self.assertEqual(self.results(self.hands), [(DAY, "right", 42)])
        response = self.post("result-new", self.hands.pk, date=DAY + timedelta(days=1))
        error = "Enter at least one hand."
        self.assertFormError(response.context["form"], "value_left", error)

    def test_wrong_values_show_an_error(self):
        add_result(self.test, 50)
        tomorrow = timezone.localdate() + timedelta(days=1)
        for data, name, error in [
            ({"date": tomorrow}, "date", "Choose today or an earlier day."),
            ({"date": DAY}, "date", "This day already has a result."),
            ({"value_both": ""}, "value_both", "Enter 0 to 9999 kg."),
            ({"value_both": "-1"}, "value_both", "Enter 0 to 9999 kg."),
            ({"value_both": "1.234"}, "value_both", "Use up to 2 decimals."),
            ({"bodyweight_kg": "7"}, "bodyweight_kg", "Enter 30 to 200 kg."),
        ]:
            with self.subTest(data):
                values = {"date": "2025-01-01", "value_both": "50"} | data
                response = self.post("result-new", self.test.pk, **values)
                self.assertFormError(response.context["form"], name, error)
        self.assertEqual(self.results(self.test), [(DAY, "both", 50)])

    def test_editing_replaces_only_that_day(self):
        other_day = DAY + timedelta(days=7)
        add_result(self.hands, 40, side="left", notes="Tired")
        add_result(self.hands, 42, side="right")
        add_result(self.hands, 44, other_day, side="right")
        form = self.get("result-edit", self.hands.pk, DAY.isoformat()).context["form"]
        self.assertEqual((form.initial["value_left"], form.initial["value_right"]), ("40", "42"))
        new_day = DAY - timedelta(days=1)
        self.post("result-edit", self.hands.pk, DAY.isoformat(), date=new_day, value_right="43")
        self.assertEqual(
            self.results(self.hands), [(new_day, "right", 43), (other_day, "right", 44)]
        )

    def test_delete_removes_only_that_day(self):
        add_result(self.test, 50)
        add_result(self.test, 51, DAY + timedelta(days=1))
        self.assertEqual(self.get("result-delete", self.test.pk, DAY.isoformat()).status_code, 405)
        self.post("result-delete", self.test.pk, DAY.isoformat())
        self.assertEqual([value for _, _, value in self.results(self.test)], [51])


class TestDefinitionTests(ProgressTestCase):
    def data(self, **extra):
        return {"name": "Test pull", "unit": "kg"} | extra

    def test_create(self):
        self.post("test-new", **self.data(per_hand="on", grip="open_hand", protocol="5 s"))
        test = Test.objects.get()
        self.assertEqual((test.per_hand, test.grip, test.protocol), (True, "open_hand", "5 s"))

    def test_unit_and_hands_lock_with_results(self):
        test = create_test()
        add_result(test, 50)
        self.post("test-edit", test.pk, **self.data(name="New name", unit="reps", per_hand="on"))
        test.refresh_from_db()
        self.assertEqual((test.name, test.unit, test.per_hand), ("New name", "kg", False))

    def test_compared_test_needs_the_same_unit_and_hands(self):
        for other, error in [
            (create_test("Test reps", "reps"), "Choose a test in kg."),
            (
                create_test("Test hands", per_hand=True),
                "Choose a test that does not test each hand.",
            ),
        ]:
            with self.subTest(other.name):
                response = self.post("test-new", **self.data(percent_of=other.pk))
                self.assertFormError(response.context["form"], "percent_of", error)
        same = create_test("Test max")
        self.post("test-new", **self.data(percent_of=same.pk))
        self.assertEqual(Test.objects.get(name="Test pull").percent_of, same)

    def test_a_test_is_not_compared_with_itself(self):
        test = create_test()
        response = self.post("test-edit", test.pk, **self.data(percent_of=test.pk))
        self.assertIn("percent_of", response.context["form"].errors)

    def test_archive_keeps_results(self):
        test = create_test()
        add_result(test, 50)
        self.post("test-archive", test.pk)
        self.assertNotContains(self.get("test-progress"), test.name)
        self.assertContains(self.get("test-archived"), test.name)
        self.assertContains(self.get("test-detail", test.pk), "50 kg")
        self.post("test-restore", test.pk)
        self.assertContains(self.get("test-progress"), test.name)

    def test_only_unused_tests_are_deleted(self):
        used, unused = create_test("Test used"), create_test("Test unused")
        add_result(used, 50)
        for test in (used, unused):
            self.post("test-delete", test.pk)
        self.assertEqual(list(Test.objects.all()), [used])


class SendsPageTests(ProgressTestCase):
    def test_week_shows_sends_outside_the_plan(self):
        climb = log_exercise(DAY + timedelta(days=6), "Test climb", "climbing")
        climb.tallies.create(grade=6, flashes=2)
        response = self.get("grades-week", week=DAY.isoformat())
        self.assertEqual([(row.grade, row.total) for row in response.context["rows"]], [(6, 2)])
        response = self.get("grades-week", week=(DAY + timedelta(days=7)).isoformat())
        self.assertContains(response, "No sends this week.")

    def test_mesocycle_opens_the_latest_started(self):
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday() + 7)
        first, second, third = create_program(
            start_date=monday, week_counts=[1, 1, 1]
        ).mesocycles.all()
        context = self.get("grades-mesocycle").context
        self.assertEqual(context["mesocycle"], second)
        self.assertEqual((context["previous"], context["next"]), (first, third))
