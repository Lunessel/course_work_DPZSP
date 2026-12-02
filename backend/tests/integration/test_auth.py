import pytest
from fastapi import Depends

from app.api.deps import require_role
from app.domain.enums import Role
from app.infrastructure.models import LoyaltyAccountRow, UserRow
from app.infrastructure.security import create_token
from tests.factories import make_user

REGISTER = {
    "email": "Anna@Example.com",
    "password": "Passw0rd!",
    "full_name": "Анна Коваль",
    "phone": "+380501112233",
}


def register(client, **overrides):
    return client.post("/api/v1/auth/register", json=REGISTER | overrides)


def test_register_logs_in_as_client(session, client):
    response = register(client, role="admin")

    assert response.status_code == 201
    assert response.json()["role"] == "client"
    cookie = response.headers["set-cookie"].lower()
    assert "access_token=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/v1/auth/me").json()["email"] == "anna@example.com"
    user = session.query(UserRow).one()
    assert session.query(LoyaltyAccountRow).filter_by(user_id=user.id).count() == 1
    assert "Passw0rd!" not in user.password_hash


def test_duplicate_email_conflicts_case_insensitively(client):
    register(client)
    response = register(client, email="ANNA@example.com")
    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


def test_login_and_logout(client):
    register(client)
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401

    response = client.post(
        "/api/v1/auth/login", json={"email": " ANNA@example.com ", "password": "Passw0rd!"}
    )
    assert response.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


@pytest.mark.parametrize(
    "email,password", [("anna@example.com", "wrong-pass"), ("nobody@example.com", "Passw0rd!")]
)
def test_bad_credentials_look_the_same(client, email, password):
    register(client)
    client.post("/api/v1/auth/logout")
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_inactive_user_cannot_log_in_or_use_token(session, client, login_as):
    user = make_user(session)
    logged_in = login_as(user)
    user.is_active = False
    session.commit()

    assert logged_in.get("/api/v1/auth/me").status_code == 401
    response = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "Passw0rd!"}
    )
    assert response.status_code == 401


def test_role_is_read_from_database_not_token(session, login_as):
    user = make_user(session, role=Role.ADMIN)
    logged_in = login_as(user)
    user.role = Role.CLIENT
    session.commit()
    assert logged_in.get("/api/v1/auth/me").json()["role"] == "client"


@pytest.mark.parametrize("token", ["garbage", create_token(999_999)])
def test_invalid_or_orphan_token(client, token):
    client.cookies.set("access_token", token)
    assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [{"password": "1234567"}, {"email": "not-an-email"}, {"phone": "abc"}, {"full_name": " "}],
)
def test_register_validation(client, overrides):
    response = register(client, **overrides)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert "1234567" not in response.text


def test_require_role(session, app, login_as):
    @app.get("/admin-only")
    def admin_only(user: UserRow = Depends(require_role(Role.ADMIN))):
        return {"id": user.id}

    assert login_as(make_user(session, role=Role.CLIENT)).get("/admin-only").status_code == 403
    assert login_as(make_user(session, role=Role.ADMIN)).get("/admin-only").status_code == 200
