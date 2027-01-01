from datetime import timedelta
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from library.models import Exercise

# Lowest and highest accepted value. Used by the forms and the database.
RANGES = {
    "sets": (1, 50),
    "reps": (1, 100),
    "problems": (1, 50),
    "load_kg": (0, 500),
    "load_left_kg": (0, 500),
    "target_rpe": (1, 10),
    "work_s": (1, 3600),
    "rep_rest_s": (0, 3600),
    "set_rest_s": (0, 3600),
    "duration_min": (1, 600),
    "edge_mm": (1, 100),
    "grade_min": (0, 17),
    "grade_max": (0, 17),
}

KIND_FIELDS = {
    Exercise.Kind.STRENGTH: [
        "sets",
        "reps",
        "load_kg",
        "load_left_kg",
        "target_rpe",
        "set_rest_s",
    ],
    Exercise.Kind.HANG: [
        "sets",
        "reps",
        "work_s",
        "rep_rest_s",
        "set_rest_s",
        "load_kg",
        "load_left_kg",
        "grip",
        "edge_mm",
    ],
    Exercise.Kind.CLIMBING: [
        "sets",
        "problems",
        "duration_min",
        "grade_min",
        "grade_max",
        "wall",
        "work_s",
        "rep_rest_s",
        "set_rest_s",
    ],
    Exercise.Kind.TIMED: ["sets", "work_s", "duration_min", "set_rest_s"],
}


def range_validators(name):
    lowest, highest = RANGES[name]
    return [MinValueValidator(lowest), MaxValueValidator(highest)]


def number_field(name, label, **options):
    return models.PositiveSmallIntegerField(
        label, null=True, blank=True, validators=range_validators(name), **options
    )


def load_field(name, label):
    return models.DecimalField(
        label,
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=range_validators(name),
    )


class Program(models.Model):
    name = models.CharField(max_length=80)
    goal = models.CharField(max_length=200, blank=True)
    start_date = models.DateField()
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.name


class Mesocycle(models.Model):
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="mesocycles")
    position = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=80)
    focus = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return self.name


class Week(models.Model):
    mesocycle = models.ForeignKey(Mesocycle, on_delete=models.CASCADE, related_name="weeks")
    position = models.PositiveSmallIntegerField()
    start_date = models.DateField()
    label = models.CharField(max_length=40, blank=True)
    is_deload = models.BooleanField("deload", default=False)

    class Meta:
        ordering = ["start_date"]

    def __str__(self):
        return f"Week {self.position}"

    @property
    def days(self):
        return [self.start_date + timedelta(days=offset) for offset in range(7)]

    @property
    def end_date(self):
        return self.start_date + timedelta(days=6)


class Session(models.Model):
    class Kind(models.TextChoices):
        CLIMBING = "climbing", "Climbing"
        FINGERS = "fingers", "Fingers"
        STRENGTH = "strength", "Strength"
        MIXED = "mixed", "Mixed"
        MOBILITY = "mobility", "Mobility"
        TEST = "test", "Test"
        OUTDOOR = "outdoor", "Outdoor"

    # Done is not a status: it comes from the log.
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        SKIPPED = "skipped", "Skipped"
        REPLACED = "replaced", "Replaced"

    week = models.ForeignKey(
        Week, on_delete=models.CASCADE, related_name="sessions", null=True, blank=True
    )
    is_reusable = models.BooleanField(default=False)
    date = models.DateField(null=True, blank=True, db_index=True)
    position = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=80)
    kind = models.CharField("type", max_length=10, choices=Kind)
    is_high = models.BooleanField("high intensity", default=False)
    status = models.CharField(max_length=8, choices=Status, default=Status.PLANNED)
    replaces = models.OneToOneField(
        "self", on_delete=models.SET_NULL, related_name="replacement", null=True, blank=True
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["date", "position"]
        constraints = [
            models.CheckConstraint(
                condition=Q(is_reusable=True, week=None, date=None)
                | Q(is_reusable=False, date__isnull=False),
                name="session_reusable_or_dated",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def is_logged(self):
        """Has a log, complete or not. The log belongs to `logbook`, so it is only read here."""
        return hasattr(self, "log")

    @property
    def is_completed(self):
        return self.is_logged and self.log.completed_at is not None

    @property
    def is_overdue(self):
        """Planned before today, without a finished log."""
        return (
            self.status == self.Status.PLANNED
            and not self.is_reusable
            and self.date < timezone.localdate()
            and not self.is_completed
        )


class Section(models.Model):
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="sections")
    position = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=80)
    rounds = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.CheckConstraint(condition=Q(rounds__range=(1, 20)), name="section_rounds_range"),
        ]

    def __str__(self):
        return self.name


class PlannedExercise(models.Model):
    class Grip(models.TextChoices):
        HALF_CRIMP = "half_crimp", "Half crimp"
        OPEN_HAND = "open_hand", "Open hand"
        THREE_FINGER_DRAG = "three_finger_drag", "3-finger drag"
        FULL_CRIMP = "full_crimp", "Full crimp"
        PINCH = "pinch", "Pinch"
        SLOPER = "sloper", "Sloper"

    GRADES = [(grade, f"V{grade}") for grade in range(18)]

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="exercises")
    position = models.PositiveSmallIntegerField()
    exercise = models.ForeignKey(
        Exercise, on_delete=models.PROTECT, related_name="planned_exercises"
    )
    target_note = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    sets = number_field("sets", "sets")
    reps = number_field("reps", "reps")
    problems = number_field("problems", "problems")
    load_kg = load_field("load_kg", "load")
    load_left_kg = load_field("load_left_kg", "left hand, if different")
    target_rpe = number_field("target_rpe", "RPE")
    work_s = number_field("work_s", "work")
    rep_rest_s = number_field("rep_rest_s", "rest between reps")
    set_rest_s = number_field("set_rest_s", "rest between sets")
    duration_min = number_field("duration_min", "duration")
    grip = models.CharField(max_length=20, choices=Grip, blank=True)
    edge_mm = number_field("edge_mm", "edge")
    grade_min = number_field("grade_min", "lowest grade", choices=GRADES)
    grade_max = number_field("grade_max", "highest grade", choices=GRADES)
    wall = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            *(
                models.CheckConstraint(
                    condition=Q(**{f"{name}__range": limits}), name=f"planned_{name}_range"
                )
                for name, limits in RANGES.items()
            ),
            models.CheckConstraint(
                condition=Q(grade_min__lte=F("grade_max")), name="planned_grade_order"
            ),
        ]

    def __str__(self):
        return self.exercise.name

    @property
    def summary(self):
        """The plan in one line, such as "4 × 6 · 60 kg"."""
        build = {
            Exercise.Kind.STRENGTH: self._strength_parts,
            Exercise.Kind.HANG: self._hang_parts,
            Exercise.Kind.CLIMBING: self._climbing_parts,
            Exercise.Kind.TIMED: self._timed_parts,
        }[self.exercise.kind]
        parts = build()
        if self.exercise.per_hand:
            parts.insert(1, "Per hand")
        if self.set_rest_s:
            parts.append(f"Rest {format_seconds(self.set_rest_s)}")
        return " · ".join(part for part in parts if part)

    def _strength_parts(self):
        amount = self.reps and (str(self.reps) if self.sets else f"{self.reps} reps")
        return [
            self._with_sets(amount),
            self._load(),
            self.target_rpe and f"RPE {self.target_rpe}",
        ]

    def _hang_parts(self):
        work = self.work_s and format_seconds(self.work_s)
        if self.reps and work:
            amount = f"{self.reps} × {work}"
        else:
            amount = work or (self.reps and f"{self.reps} reps")
        return [
            self._with_sets(amount),
            self.rep_rest_s and f"{format_seconds(self.rep_rest_s)} off",
            self._load(),
            format_hold(self.grip, self.edge_mm),
        ]

    def _climbing_parts(self):
        problems = self.problems and f"{self.problems} problem{'s' if self.problems > 1 else ''}"
        intervals = self.work_s and f"{format_seconds(self.work_s)} on"
        if intervals and self.rep_rest_s:
            intervals += f" / {format_seconds(self.rep_rest_s)} off"
        return [
            self._with_sets(problems or intervals, "round"),
            problems and intervals,
            self.duration_min and f"{self.duration_min} min",
            self._grades(),
            self.wall,
        ]

    def _timed_parts(self):
        work = self.work_s and format_seconds(self.work_s)
        duration = self.duration_min and f"{self.duration_min} min"
        return [self._with_sets(work or duration), work and duration]

    def _with_sets(self, amount, unit="set"):
        if not self.sets:
            return amount
        if amount:
            return f"{self.sets} × {amount}"
        return f"{self.sets} {unit}{'s' if self.sets > 1 else ''}"

    def _load(self):
        if self.load_kg is None:
            return ""
        load = f"{format_load(self.load_kg)} kg"
        if self.load_left_kg is not None:
            load += f", left {format_load(self.load_left_kg)} kg"
        return load

    def _grades(self):
        if self.grade_min is None and self.grade_max is None:
            return ""
        if self.grade_max is None:
            return f"V{self.grade_min}+"
        if self.grade_min is None:
            return f"Up to V{self.grade_max}"
        if self.grade_min == self.grade_max:
            return f"V{self.grade_min}"
        return f"V{self.grade_min}–V{self.grade_max}"


def format_seconds(seconds):
    if seconds >= 120 and seconds % 60 == 0:
        return f"{seconds // 60} min"
    return f"{seconds} s"


def format_hold(grip, edge_mm):
    """Such as "Half crimp · 20 mm"."""
    parts = [grip and PlannedExercise.Grip(grip).label, edge_mm and f"{edge_mm} mm"]
    return " · ".join(part for part in parts if part)


def format_load(load):
    return f"{Decimal(load).normalize():f}"
