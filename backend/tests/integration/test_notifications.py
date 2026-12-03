import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from starlette.websockets import WebSocketDisconnect

from app.config import get_settings
from app.infrastructure import realtime
from app.infrastructure.models import NotificationRow
from app.infrastructure.realtime import enqueue_after_commit
from tests.factories import make_user
from tests.integration.world import OK_CARD

ORIGIN = {"origin": get_settings().frontend_origin}


@pytest.fixture
def sent_messages(monkeypatch):
    sent = []
    monkeypatch.setattr(realtime.manager, "send_from_thread", lambda user_id, payload: sent.append((user_id, payload)))
    return sent


def test_accept_notifies_client_and_writes_history(world):
    order_id = world.place()
    world.act(order_id, "accept")

    notifications = world.client.get("/api/v1/me/notifications").json()
    assert "прийнято" in notifications[0]["text"]
    assert notifications[0]["order_id"] == order_id and notifications[0]["is_read"] is False

    history = world.client.get(f"/api/v1/orders/{order_id}").json()["history"]
    assert [h["status"] for h in history] == ["new", "accepted"]


def test_new_cash_order_notifies_manager_not_client(world):
    world.place()
    assert world.client.get("/api/v1/me/notifications").json() == []
    texts = [n["text"] for n in world.manager.get("/api/v1/me/notifications").json()]
    assert texts and texts[0].startswith("Нове замовлення")


def test_manager_learns_about_online_order_only_after_payment(world):
    order_id = world.place(payment_method="online")
    assert world.manager.get("/api/v1/me/notifications").json() == []
    world.client.post(f"/api/v1/orders/{order_id}/pay", json={"card_number": OK_CARD})
    assert len(world.manager.get("/api/v1/me/notifications").json()) == 1
    history = world.client.get(f"/api/v1/orders/{order_id}").json()["history"]
    assert [h["status"] for h in history] == ["awaiting_payment", "new"]


def test_actor_is_not_notified_about_own_action(world):
    order_id = world.place()
    world.client.post(f"/api/v1/orders/{order_id}/cancel")
    client_texts = [n["text"] for n in world.client.get("/api/v1/me/notifications").json()]
    manager_texts = [n["text"] for n in world.manager.get("/api/v1/me/notifications").json()]
    assert client_texts == []
    assert any("скасовано" in t for t in manager_texts)


def test_mark_all_read(world):
    order_id = world.place()
    world.act(order_id, "accept")
    assert world.client.post("/api/v1/me/notifications/read").status_code == 204
    assert all(n["is_read"] for n in world.client.get("/api/v1/me/notifications").json())


def test_notifications_are_private(world, session, login_as):
    world.act(world.place(), "accept")
    assert login_as(make_user(session)).get("/api/v1/me/notifications").json() == []


def test_failed_transition_leaves_no_trace(world, session, sent_messages):
    order_id = world.place()
    sent_messages.clear()
    assert world.act(order_id, "prepare").status_code == 409
    assert sent_messages == []
    session.expire_all()
    assert session.scalar(select(NotificationRow).where(NotificationRow.user_id == world.client_user.id)) is None


def test_status_change_is_pushed_to_everyone_involved(world, sent_messages):
    order_id = world.place()
    sent_messages.clear()
    world.act(order_id, "accept")
    by_user = {user_id: payload for user_id, payload in sent_messages}
    assert set(by_user) == {world.client_user.id, world.manager_user.id}
    assert by_user[world.client_user.id]["notification"]["text"].startswith("Замовлення")
    assert by_user[world.manager_user.id] == {
        "type": "order_status",
        "order_id": order_id,
        "status": "accepted",
        "notification": None,  # the manager did it, so only a refresh signal
    }


def test_rollback_sends_nothing(session, sent_messages):
    session.execute(text("SELECT 1"))  # after_rollback fires only for an open transaction
    enqueue_after_commit(session, 1, {"x": 1})
    session.rollback()
    session.commit()
    assert sent_messages == []


def test_commit_sends(session, sent_messages):
    session.execute(text("SELECT 1"))
    enqueue_after_commit(session, 1, {"x": 1})
    session.commit()
    assert sent_messages == [(1, {"x": 1})]


# --- WebSocket ----------------------------------------------------------------


def _cookie(api: TestClient) -> dict[str, str]:
    return {"cookie": f"access_token={api.cookies['access_token']}"}


def test_websocket_receives_status_change(app, world):
    order_id = world.place()
    with TestClient(app) as live:  # runs the lifespan, so the event loop is bound
        with live.websocket_connect("/api/v1/ws", headers=ORIGIN | _cookie(world.client)) as ws:
            assert world.act(order_id, "accept").status_code == 200
            message = ws.receive_json()
    assert message["order_id"] == order_id and message["status"] == "accepted"
    assert "прийнято" in message["notification"]["text"]


def test_websocket_rejects_foreign_origin(app, world):
    with TestClient(app) as live:
        with pytest.raises(WebSocketDisconnect) as closed:
            with live.websocket_connect(
                "/api/v1/ws", headers={"origin": "https://evil.example"} | _cookie(world.client)
            ):
                pass
    assert closed.value.code == 1008


def test_websocket_requires_login(app):
    with TestClient(app) as live:
        with pytest.raises(WebSocketDisconnect) as closed:
            with live.websocket_connect("/api/v1/ws", headers=ORIGIN):
                pass
    assert closed.value.code == 1008
