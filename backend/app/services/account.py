from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.errors import NotFoundError
from app.infrastructure.models import AddressRow, UserRow
from app.infrastructure.unit_of_work import unit_of_work


@dataclass(frozen=True)
class NewAddress:
    label: str
    text: str
    lat: float
    lng: float


class AddressService:
    def __init__(self, session: Session):
        self.session = session

    def list(self, user: UserRow) -> list[AddressRow]:
        query = select(AddressRow).where(AddressRow.user_id == user.id).order_by(AddressRow.id)
        return list(self.session.scalars(query))

    def create(self, user: UserRow, data: NewAddress) -> AddressRow:
        address = AddressRow(user_id=user.id, label=data.label, text=data.text, lat=data.lat, lng=data.lng)
        with unit_of_work(self.session):
            self.session.add(address)
        return address

    def delete(self, user: UserRow, address_id: int) -> None:
        """Past orders keep their own copy of the address, so deleting is safe."""
        address = self.session.get(AddressRow, address_id)
        if address is None or address.user_id != user.id:
            raise NotFoundError("Адресу не знайдено")
        with unit_of_work(self.session):
            self.session.delete(address)
