from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from library.models import Exercise


def create_exercise(name="Test lift", **extra):
    return Exercise.objects.create(**{"name": name, "kind": "strength", "category": "pull"} | extra)


def form_data(**extra):
    return {"name": "Test lift", "kind": "strength", "category": "pull", "notes": ""} | extra


class SignedOutTests(TestCase):
    def test_exercise_pages_redirect_to_login(self):
        pk = create_exercise().pk
        for name, args in [
            ("exercise-list", []),
            ("exercise-archived", []),
            ("exercise-new", []),
            ("exercise-edit", [pk]),
        ]:
            with self.subTest(name):
                url = reverse(f"library:{name}", args=args)
                self.assertRedirects(self.client.get(url), f"{reverse('core:login')}?next={url}")

    def test_delete_needs_login(self):
        exercise = create_exercise()
        self.client.post(reverse("library:exercise-delete", args=[exercise.pk]))
        self.assertTrue(Exercise.objects.filter(pk=exercise.pk).exists())


class ExerciseViewTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("climber"))
        self.list_url = reverse("library:exercise-list")
        self.archived_url = reverse("library:exercise-archived")
        self.new_url = reverse("library:exercise-new")

    def edit_url(self, exercise):
        return reverse("library:exercise-edit", args=[exercise.pk])

    def test_list_shows_preloaded_exercises_in_constant_queries(self):
        for number in range(20):
            create_exercise(f"Extra {number}")
        # Session, user and exercises.
        with self.assertNumQueries(3):
            response = self.client.get(self.list_url)
        self.assertContains(response, "Bench press")
        self.assertContains(response, "Extra 19")

    def test_empty_archive_says_so(self):
        self.assertContains(self.client.get(self.archived_url), "No archived exercises.")

    def test_create(self):
        response = self.client.post(self.new_url, form_data(per_hand="on"), follow=True)
        self.assertRedirects(response, self.list_url)
        self.assertContains(response, "Exercise saved.")
        self.assertTrue(Exercise.objects.get(name="Test lift").per_hand)

    def test_edit(self):
        exercise = create_exercise()
        self.client.post(self.edit_url(exercise), form_data(name="New name", kind="timed"))
        exercise.refresh_from_db()
        self.assertEqual((exercise.name, exercise.kind), ("New name", "timed"))

    def test_edit_can_change_only_the_case_of_a_name(self):
        exercise = create_exercise()
        self.client.post(self.edit_url(exercise), form_data(name="Test Lift"))
        exercise.refresh_from_db()
        self.assertEqual(exercise.name, "Test Lift")

    def test_changing_to_climbing_clears_per_hand(self):
        exercise = create_exercise(per_hand=True)
        self.client.post(self.edit_url(exercise), form_data(kind="climbing", per_hand="on"))
        exercise.refresh_from_db()
        self.assertEqual((exercise.kind, exercise.per_hand), ("climbing", False))

    def test_used_name_shows_error_beside_field(self):
        create_exercise()
        response = self.client.post(self.new_url, form_data(name="test LIFT"))
        self.assertFormError(response.context["form"], "name", "This name is already used.")
        self.assertEqual(Exercise.objects.filter(name__iexact="test lift").count(), 1)

    def test_first_error_gets_focus(self):
        response = self.client.post(self.new_url, form_data(kind="", category=""))
        fields = response.context["form"].fields
        self.assertIn("autofocus", fields["kind"].widget.attrs)
        self.assertNotIn("autofocus", fields["category"].widget.attrs)

    def test_archive_and_restore(self):
        exercise = create_exercise()
        self.client.post(reverse("library:exercise-archive", args=[exercise.pk]))
        self.assertNotContains(self.client.get(self.list_url), exercise.name)
        self.assertContains(self.client.get(self.archived_url), exercise.name)
        self.client.post(reverse("library:exercise-restore", args=[exercise.pk]))
        self.assertContains(self.client.get(self.list_url), exercise.name)

    def test_delete(self):
        exercise = create_exercise()
        self.client.post(reverse("library:exercise-delete", args=[exercise.pk]))
        self.assertFalse(Exercise.objects.filter(pk=exercise.pk).exists())

    def test_changes_need_post(self):
        exercise = create_exercise()
        for name in ("exercise-archive", "exercise-restore", "exercise-delete"):
            with self.subTest(name):
                url = reverse(f"library:{name}", args=[exercise.pk])
                self.assertEqual(self.client.get(url).status_code, 405)

    def test_missing_exercise_is_not_found(self):
        url = reverse("library:exercise-edit", args=[999999])
        self.assertEqual(self.client.get(url).status_code, 404)
