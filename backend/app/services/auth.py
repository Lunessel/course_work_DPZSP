from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import Role
from app.domain.errors import AuthenticationError, ConflictError
from app.infrastructure.models import LoyaltyAccountRow, UserRow
from app.infrastructure.security import hash_password, verify_password
from app.infrastructure.unit_of_work import unit_of_work


@dataclass(frozen=True)
class Registration:
    email: str
    password: str
    full_name: str
    phone: str


class AuthService:
    def __init__(self, session: Session):
        self.session = session

    def register(self, data: Registration) -> UserRow:
        """Public sign-up always creates a client; other roles are assigned by the admin."""
        email = data.email.strip().lower()
        if self._find(email):
            raise ConflictError("Користувач з таким email вже існує", code="email_taken")
        user = UserRow(
            email=email,
            password_hash=hash_password(data.password),
            full_name=data.full_name.strip(),
            phone=data.phone.strip(),
            role=Role.CLIENT,
        )
        try:
            with unit_of_work(self.session):
                self.session.add(user)
                self.session.flush()
                self.session.add(LoyaltyAccountRow(user_id=user.id))
        except IntegrityError as error:  # two sign-ups with the same email at once
            raise ConflictError("Користувач з таким email вже існує", code="email_taken") from error
        return user

    def authenticate(self, email: str, password: str) -> UserRow:
        user = self._find(email.strip().lower())
        password_ok = verify_password(user.password_hash if user else None, password)
        if user is None or not password_ok or not user.is_active:
            raise AuthenticationError("Невірний email або пароль", code="invalid_credentials")
        return user

    def _find(self, email: str) -> UserRow | None:
        return self.session.scalar(select(UserRow).where(UserRow.email == email))
