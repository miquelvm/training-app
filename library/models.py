from django.db import models
from django.db.models.functions import Lower


class Exercise(models.Model):
    class Kind(models.TextChoices):
        STRENGTH = "strength", "Strength"
        HANG = "hang", "Hang/pull"
        CLIMBING = "climbing", "Climbing"
        TIMED = "timed", "Timed"

    class Category(models.TextChoices):
        FINGERS = "fingers", "Fingers"
        PULL = "pull", "Pull"
        PUSH = "push", "Push"
        LEGS = "legs", "Legs"
        CORE = "core", "Core"
        POWER = "power", "Power"
        ENDURANCE = "endurance", "Endurance"
        TECHNIQUE = "technique", "Technique"
        MOBILITY = "mobility", "Mobility"
        CONDITIONING = "conditioning", "Conditioning"

    name = models.CharField(max_length=80)
    kind = models.CharField("type", max_length=10, choices=Kind)
    category = models.CharField(max_length=12, choices=Category)
    per_hand = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = [Lower("name")]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="exercise_name_unique"),
            models.CheckConstraint(
                condition=~models.Q(kind="climbing", per_hand=True),
                name="exercise_climbing_not_per_hand",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def is_used(self):
        return self.planned_exercises.exists() or self.exercise_logs.exists()


class StyleTag(models.Model):
    name = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
