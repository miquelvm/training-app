from .models import Exercise


def exercises_by_category(archived: bool = False) -> list[tuple[str, list[Exercise]]]:
    """Category names with their exercises. Empty categories are left out."""
    exercises = list(Exercise.objects.filter(is_archived=archived))
    groups = [
        (category.label, [e for e in exercises if e.category == category])
        for category in Exercise.Category
    ]
    return [group for group in groups if group[1]]
