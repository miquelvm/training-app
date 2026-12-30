import sqlite3
from contextlib import closing

from django.db import connection
from django.utils import timezone

from .models import AppState


def copy_database() -> bytes:
    """A consistent copy of the live database, without sign-ins.

    Never call this inside a transaction: SQLite would wait for it forever.
    """
    connection.ensure_connection()
    # In memory, so the card is not written. Autocommit, because VACUUM refuses a transaction.
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as copy:
        connection.connection.backup(copy)
        copy.execute("DELETE FROM django_session")
        copy.execute("VACUUM")  # Deleted rows stay readable in the file until this.
        return copy.serialize()


def record_download() -> None:
    AppState.objects.update_or_create(pk=1, defaults={"last_download_at": timezone.now()})
