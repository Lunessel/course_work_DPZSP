from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.infrastructure.db import get_session
from app.infrastructure.models import NotificationRow, UserRow
from app.infrastructure.unit_of_work import unit_of_work

router = APIRouter(prefix="/me/notifications", tags=["notifications"])


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int | None
    text: str
    is_read: bool
    created_at: datetime


@router.get("", response_model=list[NotificationOut])
def list_notifications(user: UserRow = Depends(current_user), session: Session = Depends(get_session)):
    """The latest 30 notifications, newest first. Available to every role."""
    query = (
        select(NotificationRow)
        .where(NotificationRow.user_id == user.id)
        .order_by(NotificationRow.id.desc())
        .limit(30)
    )
    return list(session.scalars(query))


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(user: UserRow = Depends(current_user), session: Session = Depends(get_session)) -> None:
    with unit_of_work(session):
        session.execute(
            update(NotificationRow)
            .where(NotificationRow.user_id == user.id, NotificationRow.is_read.is_(False))
            .values(is_read=True)
        )
