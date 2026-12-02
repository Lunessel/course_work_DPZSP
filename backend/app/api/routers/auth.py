from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AUTH_COOKIE, current_user
from app.api.schemas.auth import LoginIn, RegisterIn, UserOut
from app.config import get_settings
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.infrastructure.security import create_token
from app.services.auth import AuthService, Registration

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookie(response: Response, user: UserRow) -> None:
    settings = get_settings()
    response.set_cookie(
        AUTH_COOKIE,
        create_token(user.id),
        max_age=settings.token_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, response: Response, session: Session = Depends(get_session)):
    user = AuthService(session).register(Registration(**data.model_dump()))
    _set_auth_cookie(response, user)
    return user


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, session: Session = Depends(get_session)):
    user = AuthService(session).authenticate(data.email, data.password)
    _set_auth_cookie(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(AUTH_COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: UserRow = Depends(current_user)):
    return user
