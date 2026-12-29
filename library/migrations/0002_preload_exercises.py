from django.db import migrations

# (category, type, per hand, names)
EXERCISES = [
    ("fingers", "hang", False, ["Max hang", "Repeaters", "Density hang"]),
    ("fingers", "hang", True, ["One-arm hang", "Block pull"]),
    ("fingers", "strength", False, ["Finger curl"]),
    (
        "pull",
        "strength",
        False,
        ["Pull-up", "Inverted row", "Lat pull-down", "Biceps curl", "Face pull"],
    ),
    ("pull", "strength", True, ["One-arm row"]),
    ("pull", "timed", True, ["Lock-off"]),
    ("push", "strength", False, ["Push-up", "Dip", "Bench press", "Overhead press"]),
    ("push", "strength", True, ["External rotation"]),
    ("legs", "strength", False, ["Squat", "Deadlift", "Romanian deadlift", "Calf raise"]),
    ("core", "strength", False, ["Hanging leg raise", "Ab wheel"]),
    ("core", "timed", False, ["Plank", "Hollow hold", "Front lever"]),
    ("power", "climbing", False, ["Limit bouldering", "Board climbing"]),
    ("power", "strength", False, ["Campus board", "Explosive pull-up"]),
    (
        "endurance",
        "climbing",
        False,
        ["Boulder 4×4", "Linked boulders", "Climbing intervals", "Easy continuous climbing"],
    ),
    ("technique", "climbing", False, ["Movement drills", "Silent feet", "Volume bouldering"]),
    (
        "mobility",
        "timed",
        False,
        ["Hip mobility", "Shoulder mobility", "Hamstring stretch", "Forearm stretch"],
    ),
    ("conditioning", "timed", False, ["Easy run", "Cycling", "Skipping rope"]),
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
