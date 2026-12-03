"""WebSocket delivery: messages leave only after the database transaction commits.

Use cases run in FastAPI's worker threads, while sockets live on the event
loop, so messages are handed over with `run_coroutine_threadsafe`. A message
queued in a transaction that is rolled back is simply dropped.
"""

import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket
from sqlalchemy import event
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)
OUTBOX = "realtime_outbox"


class ConnectionManager:
    def __init__(self) -> None:
        self._sockets: dict[int, set[WebSocket]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def add(self, user_id: int, ws: WebSocket) -> None:
        self._sockets[user_id].add(ws)

    def remove(self, user_id: int, ws: WebSocket) -> None:
        sockets = self._sockets.get(user_id)
        if sockets is None:
            return
        sockets.discard(ws)
        if not sockets:
            del self._sockets[user_id]

    async def send(self, user_id: int, payload: dict[str, Any]) -> None:
        for ws in tuple(self._sockets.get(user_id, ())):
            try:
                await ws.send_json(payload)
            except Exception:  # noqa: BLE001 - a dead socket must not affect the others
                self.remove(user_id, ws)

    def send_from_thread(self, user_id: int, payload: dict[str, Any]) -> None:
        if self._loop is not None and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self.send(user_id, payload), self._loop)


manager = ConnectionManager()


def enqueue_after_commit(session: Session, user_id: int, payload: dict[str, Any]) -> None:
    session.info.setdefault(OUTBOX, []).append((user_id, payload))


@event.listens_for(Session, "after_commit")
def _send_outbox(session: Session) -> None:
    for user_id, payload in session.info.pop(OUTBOX, []):
        try:
            manager.send_from_thread(user_id, payload)
        except Exception:  # noqa: BLE001 - the data is committed; a lost push is re-read via REST
            log.exception("realtime message was not sent")


@event.listens_for(Session, "after_rollback")
def _drop_outbox(session: Session) -> None:
    session.info.pop(OUTBOX, None)
