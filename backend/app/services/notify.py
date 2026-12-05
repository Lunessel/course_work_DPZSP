from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus
from app.infrastructure.models import NotificationRow
from app.infrastructure.realtime import enqueue_after_commit


def push_order_update(
    session: Session, user_id: int, order_id: int, status: OrderStatus, text: str | None
) -> None:
    """Sends a live update after commit; with `text`, also stores a notification."""
    notification = None
    if text is not None:
        row = NotificationRow(user_id=user_id, order_id=order_id, text=text)
        session.add(row)
        session.flush()
        notification = {"id": row.id, "text": row.text}
    payload = {"type": "order_status", "order_id": order_id, "status": status.value, "notification": notification}
    enqueue_after_commit(session, user_id, payload)
