from django.utils import timezone

from logbook.models import SessionLog
from logbook.queries import session_entries


def log_session(session, completed=True):
    return SessionLog.objects.create(
        session=session, outcome="ok", completed_at=timezone.now() if completed else None
    )


def entries_of(session):
    """Fresh entries by exercise name."""
    session = type(session).objects.get(pk=session.pk)
    sections, added = session_entries(session)
    entries = [entry for _, section_entries in sections for entry in section_entries] + added
    return {entry.exercise.name: entry for entry in entries}
