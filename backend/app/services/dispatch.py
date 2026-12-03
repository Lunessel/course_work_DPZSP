from sqlalchemy import text
from sqlalchemy.orm import Session

DISPATCH_LOCK_KEY = 4201


def dispatch_lock(session: Session) -> None:
    """Serialises status changes and courier assignment.

    Take it FIRST in the transaction, before any row locks, so every use case
    locks in the same order and two of them cannot deadlock. It is released on
    commit or rollback.
    """
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": DISPATCH_LOCK_KEY})
