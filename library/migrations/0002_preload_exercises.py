from django.db import migrations

# (category, type, per hand, names)
EXERCISES = [
    (
        "fingers",
        "hang",
        True,
        ["Block pull", "Max pull", "Density pull", "Repeaters", "RFD pull", "Sub-max pull"],
    ),
    (
        "pull",
        "strength",
        False,
        [
            "Weighted pull-up",
            "Scapular pull-up",
            "Pendlay row",
            "Inverted row",
            "Archer row",
            "Band pull-apart",
        ],
    ),
    ("pull", "strength", True, ["Single-arm row"]),
    ("push", "strength", False, ["Bench press", "Overhead press"]),
    ("push", "strength", True, ["External rotation"]),
    ("legs", "strength", False, ["Deadlift", "Romanian deadlift"]),
    (
        "core",
        "strength",
        False,
        [
            "Hanging leg raise",
            "Hanging knee-to-elbow",
            "Pallof press",
            "Side plank reach",
            "Dragon flag",
            "Ab wheel",
            "Med-ball slam",
        ],
    ),
    ("core", "timed", False, ["Hollow hold", "Hollow rock", "Side plank", "Dead bug"]),
    (
        "power",
        "climbing",
        False,
        ["Limit bouldering", "Power bouldering", "Board climbing", "Projecting"],
    ),
    (
        "power",
        "strength",
        False,
        [
            "Campus board",
            "Feet-on campus board",
            "Explosive pull-up",
            "Explosive bent-over row",
            "Barbell high pull",
            "Plyo push-up",
            "Jump squat",
            "Box jump",
            "Single-leg hop",
        ],
    ),
    (
        "endurance",
        "climbing",
        False,
        ["Boulder 4×4", "Linked boulders", "Climbing intervals", "ARC climbing"],
    ),
    (
        "technique",
        "climbing",
        False,
        [
            "Easy climbing",
            "Volume bouldering",
            "Flash pyramid",
            "Weak-style bouldering",
            "Coordination drills",
            "Silent feet",
            "No-hands slab",
            "Static climbing",
        ],
    ),
    ("mobility", "strength", False, ["Wrist extension curl", "Eccentric wrist curl"]),
    (
        "mobility",
        "timed",
        False,
        [
            "Shoulder CARs",
            "Band dislocate",
            "Prone Y-T-W raise",
            "Sleeper stretch",
            "Doorway pec stretch",
            "Decompression hang",
            "Wrist circles",
            "Forearm stretch",
            "T-spine rotation",
            "Open-book rotation",
            "Thread the needle",
            "Foam roll extension",
            "Hip 90/90",
            "Pigeon stretch",
            "Frog stretch",
            "Leg swings",
            "Cossack squat",
            "Deep squat hold",
            "Standing high-step hold",
            "Banded knee raise",
            "Ankle and knee prep",
        ],
    ),
    ("conditioning", "timed", False, ["Skipping rope", "Rower", "Cycling", "Brisk walk"]),
]


def preload(apps, schema_editor):
    Exercise = apps.get_model("library", "Exercise")
    existing = {name.lower() for name in Exercise.objects.values_list("name", flat=True)}
    Exercise.objects.bulk_create(
        Exercise(name=name, kind=kind, category=category, per_hand=per_hand)
        for category, kind, per_hand, names in EXERCISES
        for name in names
        if name.lower() not in existing
    )


class Migration(migrations.Migration):
    dependencies = [("library", "0001_initial")]

    # Undoing keeps the rows: they may have been edited since.
    operations = [migrations.RunPython(preload, migrations.RunPython.noop)]
