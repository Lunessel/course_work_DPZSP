import pytest

from tests.factories import make_restaurant, make_user


def complete(world, order_id):
    for action in ("accept", "prepare", "ready", "hand-over"):
        assert world.act(order_id, action).status_code == 200


def review(world, order_id, rating=5, text="Дуже смачно"):
    return world.client.post(f"/api/v1/orders/{order_id}/review", json={"rating": rating, "text": text})


def test_review_completed_order_updates_rating(world):
    first, second = world.place(), world.place()
    complete(world, first)
    complete(world, second)
    response = review(world, first, 5)
    assert response.status_code == 201, response.text
    assert response.json()["review"] == {"rating": 5, "text": "Дуже смачно"}
    review(world, second, 2, "  Холодне  ")

    restaurant = world.client.get(f"/api/v1/restaurants/{world.restaurant.id}").json()
    assert restaurant["rating"] == 3.5 and restaurant["reviews_count"] == 2
    texts = [r["text"] for r in world.client.get(f"/api/v1/restaurants/{world.restaurant.id}/reviews").json()]
    assert "Холодне" in texts  # trimmed


def test_only_one_review_per_order(world):
    order_id = world.place()
    complete(world, order_id)
    review(world, order_id)
    again = review(world, order_id, 1)
    assert again.status_code == 409 and again.json()["code"] == "already_reviewed"


def test_review_needs_completed_order(world):
    order_id = world.place()
    response = review(world, order_id)
    assert response.status_code == 409 and response.json()["code"] == "not_completed"
    assert world.client.get(f"/api/v1/orders/{order_id}").json()["review"] is None


@pytest.mark.parametrize("rating", [0, 6])
def test_rating_out_of_range(world, rating):
    order_id = world.place()
    complete(world, order_id)
    assert review(world, order_id, rating).status_code == 422


def test_foreign_order_review_is_404(world, session, login_as):
    order_id = world.place()
    complete(world, order_id)
    stranger = login_as(make_user(session))
    assert stranger.post(f"/api/v1/orders/{order_id}/review", json={"rating": 5}).status_code == 404


# --- favourites -----------------------------------------------------------------


def test_favorites_add_list_remove_idempotently(world, session):
    other = make_restaurant(session)
    for _ in range(2):
        assert world.client.put(f"/api/v1/me/favorites/{world.restaurant.id}").status_code == 204
    favorites = world.client.get("/api/v1/me/favorites").json()
    assert [r["id"] for r in favorites] == [world.restaurant.id] and favorites[0]["is_favorite"] is True
    catalog = {r["id"]: r["is_favorite"] for r in world.client.get("/api/v1/restaurants").json()}
    assert catalog == {world.restaurant.id: True, other.id: False}

    for _ in range(2):
        assert world.client.delete(f"/api/v1/me/favorites/{world.restaurant.id}").status_code == 204
    assert world.client.get("/api/v1/me/favorites").json() == []


def test_favorite_of_unknown_restaurant(world):
    assert world.client.put("/api/v1/me/favorites/999999").status_code == 404


def test_favorites_are_personal(world, session, login_as):
    world.client.put(f"/api/v1/me/favorites/{world.restaurant.id}")
    assert login_as(make_user(session)).get("/api/v1/me/favorites").json() == []
