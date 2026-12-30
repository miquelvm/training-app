from django.db import migrations

STYLES = [
    "Sloper",
    "Crimp",
    "Pinch",
    "Roof",
    "Undercling",
    "Compression",
    "Dynamic",
    "Coordination",
    "Slab",
]


def preload(apps, schema_editor):
    StyleTag = apps.get_model("library", "StyleTag")
    existing = {name.lower() for name in StyleTag.objects.values_list("name", flat=True)}
    StyleTag.objects.bulk_create(
        StyleTag(name=name) for name in STYLES if name.lower() not in existing
    )


class Migration(migrations.Migration):
    dependencies = [("library", "0003_styletag")]

    # Undoing keeps the rows: logs may use them.
    operations = [migrations.RunPython(preload, migrations.RunPython.noop)]
