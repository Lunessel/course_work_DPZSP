from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import AUTH_COOKIE
from app.config import get_settings
from app.domain.errors import AuthenticationError
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import UserRow
from app.infrastructure.realtime import manager
from app.infrastructure.security import decode_token

router = APIRouter(tags=["realtime"])


def _active_user_id(token: str | None) -> int | None:
    if not token:
        return None
    try:
        user_id = decode_token(token)
    except AuthenticationError:
        return None
    with SessionLocal() as session:
        user = session.get(UserRow, user_id)
        return user.id if user is not None and user.is_active else None


@router.websocket("/ws")
async def updates(ws: WebSocket) -> None:
    """Server -> browser pushes about the user's orders. Clients re-read data via REST on reconnect."""
    # Browsers send cookies with cross-site WebSocket requests too, so the Origin is checked explicitly.
    if ws.headers.get("origin") != get_settings().frontend_origin:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user_id = await run_in_threadpool(_active_user_id, ws.cookies.get(AUTH_COOKIE))
    if user_id is None:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws.accept()
    manager.add(user_id, ws)
    try:
        while True:
            await ws.receive_text()  # nothing is expected from the browser; this waits for disconnect
    except WebSocketDisconnect:
        pass
    finally:
        manager.remove(user_id, ws)
