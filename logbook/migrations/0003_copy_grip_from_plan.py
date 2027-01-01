from django.db import migrations
from django.db.models import OuterRef, Subquery


def copy_grip(apps, schema_editor):
    ExerciseLog = apps.get_model("logbook", "ExerciseLog")
    PlannedExercise = apps.get_model("planning", "PlannedExercise")
    plan = PlannedExercise.objects.filter(pk=OuterRef("planned_exercise"))
    ExerciseLog.objects.exclude(planned_exercise=None).update(
        grip=Subquery(plan.values("grip")), edge_mm=Subquery(plan.values("edge_mm"))
    )


class Migration(migrations.Migration):
    dependencies = [("logbook", "0002_exercise_log_grip")]

    # Undoing needs nothing: the plan still has the values.
    operations = [migrations.RunPython(copy_grip, migrations.RunPython.noop)]
