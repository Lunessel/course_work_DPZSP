from collections.abc import Callable

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.domain.enums import Role
from app.domain.errors import AuthenticationError, ForbiddenError
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.infrastructure.security import decode_token

AUTH_COOKIE = "access_token"


def current_user(
    access_token: str | None = Cookie(default=None),
    session: Session = Depends(get_session),
) -> UserRow:
    if not access_token:
        raise AuthenticationError("Потрібно увійти")
    # Role and is_active come from the database on every request, never from the token.
    user = session.get(UserRow, decode_token(access_token))
    if user is None or not user.is_active:
        raise AuthenticationError("Сесія недійсна. Увійдіть знову.")
    return user


def optional_user(
    access_token: str | None = Cookie(default=None),
    session: Session = Depends(get_session),
) -> UserRow | None:
    """For public pages: a missing or broken session just means an anonymous visitor."""
    if not access_token:
        return None
    try:
        return current_user(access_token, session)
    except AuthenticationError:
        return None


def require_role(*roles: Role) -> Callable[..., UserRow]:
    def dependency(user: UserRow = Depends(current_user)) -> UserRow:
        if Role(user.role) not in roles:
            raise ForbiddenError("Недостатньо прав")
        return user

    return dependency
