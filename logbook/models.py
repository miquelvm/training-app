from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from library.models import Exercise, StyleTag
from planning.models import RANGES, PlannedExercise, Session, format_load, format_seconds

# Lowest and highest accepted value. Used by the forms and the database.
SET_RANGES = {"reps": (0, 100), "seconds": (0, 36000), "load_kg": (0, 500), "rpe": (1, 10)}
COUNT_RANGE = (0, 999)
TRIES_RANGE = (1, 999)
GRADE_RANGE = (0, 17)

# What a set records for each type. Climbing is tallied instead.
SET_FIELDS = {
    Exercise.Kind.STRENGTH: ["reps", "load_kg", "rpe"],
    Exercise.Kind.HANG: ["reps", "seconds", "load_kg"],
    Exercise.Kind.TIMED: ["seconds"],
    Exercise.Kind.CLIMBING: [],
}


def validators(limits):
    lowest, highest = limits
    return [MinValueValidator(lowest), MaxValueValidator(highest)]


def number_field(label, limits, **options):
    return models.PositiveSmallIntegerField(label, validators=validators(limits), **options)


def optional_number(label, limits):
    return number_field(label, limits, null=True, blank=True)


def range_constraint(name, field, limits):
    return models.CheckConstraint(condition=Q(**{f"{field}__range": limits}), name=name)


class SessionLog(models.Model):
    class Outcome(models.TextChoices):
        GREAT = "great", "Great"
        OK = "ok", "OK"
        BAD = "bad", "Bad"
        INJURED = "injured", "Injured"

    session = models.OneToOneField(Session, on_delete=models.PROTECT, related_name="log")
    readiness = optional_number("readiness", (1, 5))
    rpe = optional_number("RPE", (1, 10))
    outcome = models.CharField(max_length=7, choices=Outcome, blank=True)
    injury_area = models.CharField("body part", max_length=60, blank=True)
    notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            range_constraint("session_log_readiness_range", "readiness", (1, 5)),
            range_constraint("session_log_rpe_range", "rpe", (1, 10)),
            models.CheckConstraint(
                condition=Q(completed_at=None) | ~Q(outcome=""),
                name="session_log_completed_has_outcome",
            ),
        ]

    def __str__(self):
        return f"Log of {self.session}"


class ExerciseLog(models.Model):
    session_log = models.ForeignKey(
        SessionLog, on_delete=models.CASCADE, related_name="exercise_logs"
    )
    # Empty when the exercise was added while logging, or later removed from the plan.
    planned_exercise = models.ForeignKey(
        PlannedExercise, on_delete=models.SET_NULL, related_name="logs", null=True, blank=True
    )
    exercise = models.ForeignKey(Exercise, on_delete=models.PROTECT, related_name="exercise_logs")
    position = models.PositiveSmallIntegerField()
    done = models.BooleanField(null=True)
    # Copied from the plan, so that the load history survives changes to the plan.
    grip = models.CharField(max_length=20, choices=PlannedExercise.Grip, blank=True)
    edge_mm = optional_number("edge", RANGES["edge_mm"])
    notes = models.TextField(blank=True)
    styles = models.ManyToManyField(StyleTag, related_name="exercise_logs", blank=True)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["session_log", "planned_exercise"], name="exercise_log_once_per_plan"
            ),
            range_constraint("exercise_log_edge_mm_range", "edge_mm", RANGES["edge_mm"]),
        ]

    def __str__(self):
        return self.exercise.name


class SetLog(models.Model):
    class Side(models.TextChoices):
        BOTH = "both", "Both"
        LEFT = "left", "Left"
        RIGHT = "right", "Right"

    exercise_log = models.ForeignKey(ExerciseLog, on_delete=models.CASCADE, related_name="sets")
    number = models.PositiveSmallIntegerField()
    side = models.CharField(max_length=5, choices=Side, default=Side.BOTH)
    reps = optional_number("reps", SET_RANGES["reps"])
    seconds = optional_number("seconds", SET_RANGES["seconds"])
    load_kg = models.DecimalField(
        "load",
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=validators(SET_RANGES["load_kg"]),
    )
    rpe = optional_number("RPE", SET_RANGES["rpe"])

    class Meta:
        # "left" sorts before "right".
        ordering = ["number", "side"]
        constraints = [
            models.UniqueConstraint(
                fields=["exercise_log", "number", "side"], name="set_log_unique"
            ),
            *(
                range_constraint(f"set_log_{name}_range", name, limits)
                for name, limits in SET_RANGES.items()
            ),
        ]

    def __str__(self):
        return self.label

    @property
    def label(self):
        if self.side == self.Side.BOTH:
            return str(self.number)
        return f"{self.number} {self.get_side_display()}"

    @property
    def summary(self):
        """The set in one line, such as "6 reps · 60 kg"."""
        reps = self.reps is not None and self.reps
        work = self.seconds is not None and format_seconds(self.seconds)
        if reps is not False and work:
            amount = f"{reps} × {work}"
        else:
            amount = work or (f"{reps} reps" if reps is not False else "")
        load = self.load_kg is not None and f"{format_load(self.load_kg)} kg"
        parts = [amount, load, self.rpe and f"RPE {self.rpe}"]
        # Lines break between the parts, not inside "22.5 kg".
        return " · ".join(part.replace(" ", "\N{NO-BREAK SPACE}") for part in parts if part)


class ClimbTally(models.Model):
    exercise_log = models.ForeignKey(ExerciseLog, on_delete=models.CASCADE, related_name="tallies")
    grade = number_field("grade", GRADE_RANGE)
    flashes = number_field("flashes", COUNT_RANGE, default=0)
    # Sent after more than one try. Flashes are not included.
    sends = number_field("sends", COUNT_RANGE, default=0)
    failed_tries = number_field("failed tries", COUNT_RANGE, default=0)

    COUNTS = ["flashes", "sends", "failed_tries"]

    class Meta:
        ordering = ["grade"]
        constraints = [
            models.UniqueConstraint(fields=["exercise_log", "grade"], name="climb_tally_unique"),
            range_constraint("climb_tally_grade_range", "grade", GRADE_RANGE),
            range_constraint("climb_tally_flashes_range", "flashes", COUNT_RANGE),
            range_constraint("climb_tally_sends_range", "sends", COUNT_RANGE),
            range_constraint("climb_tally_failed_tries_range", "failed_tries", COUNT_RANGE),
        ]

    def __str__(self):
        return f"V{self.grade}"

    @property
    def is_empty(self):
        return not (self.flashes or self.sends or self.failed_tries)


class NamedClimb(models.Model):
    class Kind(models.TextChoices):
        GYM = "gym", "Climbing gym"
        MOONBOARD_40 = "moonboard_40", "Moonboard 40°"
        MOONBOARD_25 = "moonboard_25", "Moonboard 25°"
        SPRAYWALL = "spraywall", "Spraywall"
        OUTDOORS = "outdoors", "Outdoors"

    # V0 to V10. The database accepts every grade, so this can be raised freely.
    GRADES = PlannedExercise.GRADES[:11]

    name = models.CharField(max_length=80)
    kind = models.CharField("type", max_length=12, choices=Kind, default=Kind.GYM)
    grade = number_field("grade", GRADE_RANGE, choices=GRADES)
    place = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [range_constraint("named_climb_grade_range", "grade", GRADE_RANGE)]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("logbook:climb-detail", args=[self.pk])


class ClimbAttempt(models.Model):
    named_climb = models.ForeignKey(NamedClimb, on_delete=models.PROTECT, related_name="attempts")
    session_log = models.ForeignKey(
        SessionLog, on_delete=models.CASCADE, related_name="climb_attempts"
    )
    tries = number_field("tries", TRIES_RANGE, default=1)
    sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["named_climb", "session_log"], name="climb_attempt_unique"
            ),
            range_constraint("climb_attempt_tries_range", "tries", TRIES_RANGE),
        ]

    def __str__(self):
        return self.named_climb.name
