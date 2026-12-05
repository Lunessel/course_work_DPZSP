from sqlalchemy import select

from app.domain.enums import PaymentStatus, Role
from app.infrastructure.models import PaymentRow
from tests.factories import make_address, make_dish, make_restaurant, make_user

OK_CARD = "4242 4242 4242 4242"


class World:
    """A restaurant with its manager and a client who can place orders there."""

    def __init__(self, session, login_as):
        self.session = session
        self.manager_user = make_user(session, role=Role.MANAGER)
        self.restaurant = make_restaurant(session, manager=self.manager_user)
        self.dish = make_dish(session, self.restaurant, price="150")
        self.client_user = make_user(session)
        self.client = login_as(self.client_user)
        self.manager = login_as(self.manager_user)
        self.address = make_address(session, self.client_user, lat=49.8500, lng=24.0500)

    def place(self, payment_method="cash", delivery_type="pickup") -> int:
        body = {
            "restaurant_id": self.restaurant.id,
            "items": [{"dish_id": self.dish.id, "quantity": 2}],
            "delivery_type": delivery_type,
            "payment_method": payment_method,
        }
        if delivery_type != "pickup":
            body["address_id"] = self.address.id
        response = self.client.post("/api/v1/orders", json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def place_delivery(self) -> int:
        return self.place(delivery_type="standard")

    def act(self, order_id: int, action: str):
        return self.manager.post(f"/api/v1/manager/orders/{order_id}/{action}")

    def payment_status(self, order_id: int) -> PaymentStatus:
        self.session.expire_all()
        return self.session.scalar(select(PaymentRow.status).where(PaymentRow.order_id == order_id))
