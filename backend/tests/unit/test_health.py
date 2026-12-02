import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.domain.errors import ConflictError
from app.main import create_app


class Payload(BaseModel):
    quantity: int


@pytest.fixture
def client():
    app = create_app()

    @app.get("/conflict")
    def conflict():
        raise ConflictError("Конфлікт", {"id": 1})

    @app.post("/payload")
    def payload(data: Payload):
        return data

    return TestClient(app)


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route_uses_error_format(client):
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert set(response.json()) == {"code", "message", "details"}


def test_domain_error_is_mapped(client):
    response = client.get("/conflict")
    assert response.status_code == 409
    assert response.json() == {"code": "conflict", "message": "Конфлікт", "details": {"id": 1}}


def test_validation_error_does_not_echo_input(client):
    response = client.post("/payload", json={"quantity": "secret-value"})
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert response.json()["details"]["errors"][0]["loc"] == ["body", "quantity"]
    assert "secret-value" not in response.text
