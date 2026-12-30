from django.db import models

from logbook.models import SetLog, range_constraint, validators
from planning.models import PlannedExercise, format_load

# Lowest and highest accepted value. Used by the forms and the database.
VALUE_RANGE = (0, 9999)
BODYWEIGHT_RANGE = (30, 200)


def decimal_field(label, limits, **options):
    return models.DecimalField(
        label, max_digits=6, decimal_places=2, validators=validators(limits), **options
    )


class Test(models.Model):
    name = models.CharField(max_length=80)
    protocol = models.TextField(blank=True)
    unit = models.CharField(max_length=12)
    grip = models.CharField(max_length=20, choices=PlannedExercise.Grip, blank=True)
    per_hand = models.BooleanField(default=False)
    show_bodyweight_percent = models.BooleanField("show % of bodyweight", default=False)
    percent_of = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="compared_tests",
        null=True,
        blank=True,
        verbose_name="show % of another test",
    )
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name

    @property
    def is_used(self):
        return self.results.exists() or self.compared_tests.exists()


class TestResult(models.Model):
    Side = SetLog.Side

    test = models.ForeignKey(Test, on_delete=models.PROTECT, related_name="results")
    date = models.DateField()
    side = models.CharField(max_length=5, choices=Side, default=Side.BOTH)
    value = decimal_field("result", VALUE_RANGE)
    bodyweight_kg = decimal_field("bodyweight", BODYWEIGHT_RANGE, null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        # "left" sorts before "right".
        ordering = ["date", "side"]
        constraints = [
            models.UniqueConstraint(fields=["test", "date", "side"], name="test_result_unique"),
            range_constraint("test_result_value_range", "value", VALUE_RANGE),
            range_constraint("test_result_bodyweight_range", "bodyweight_kg", BODYWEIGHT_RANGE),
        ]

    def __str__(self):
        return f"{format_load(self.value)} {self.test.unit}"
