from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas.orders import QuoteIn, QuoteOut
from app.domain.enums import Role
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.services.checkout import CheckoutService

router = APIRouter(prefix="/orders", tags=["orders"])
client_only = require_role(Role.CLIENT)


@router.post("/quote", response_model=QuoteOut)
def quote(data: QuoteIn, user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    """Prices a cart without creating an order."""
    return QuoteOut.from_quote(CheckoutService(session).quote(user, data.to_request()))
