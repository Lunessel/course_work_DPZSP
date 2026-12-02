from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


@contextmanager
def unit_of_work(session: Session) -> Iterator[Session]:
    """Commits the use case on success and rolls it back on any error.

    The commit lives here rather than in a FastAPI dependency, because code after
    `yield` in a dependency may run after the response has already been sent.
    """
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
