from app.infrastructure.models import FavoriteRow
from tests.factories import make_dish, make_restaurant, make_review, make_user

URL = "/api/v1/restaurants"


def names(response):
    assert response.status_code == 200, response.text
    return {r["name"] for r in response.json()}


def test_filters_combine(session, client):
    a = make_restaurant(session, name="Alfa", cuisine="italian", prep_minutes=10)
    b = make_restaurant(session, name="Beta", cuisine="japanese", prep_minutes=50)
    make_dish(session, a, price="100")
    make_dish(session, b, price="400")

    assert names(client.get(URL)) == {"Alfa", "Beta"}
    assert names(client.get(URL, params={"cuisine": "italian"})) == {"Alfa"}
    assert names(client.get(URL, params={"max_price": 200})) == {"Alfa"}
    # default distance 3 km * 4 min/km = 12 min on the road
    assert names(client.get(URL, params={"max_time": 22})) == {"Alfa"}
    assert names(client.get(URL, params={"max_time": 21})) == set()
    assert names(client.get(URL, params={"q": "bet"})) == {"Beta"}
    assert names(client.get(URL, params={"cuisine": "italian", "max_price": 50})) == set()


def test_search_treats_wildcards_literally(session, client):
    make_restaurant(session, name="Alfa")
    assert names(client.get(URL, params={"q": "%"})) == set()


def test_summary_fields(session, client):
    restaurant = make_restaurant(session, prep_minutes=20)
    make_dish(session, restaurant, price="100")
    make_dish(session, restaurant, price="151")
    make_dish(session, restaurant, price="900", is_available=False)
    author = make_user(session)
    make_review(session, author, restaurant, rating=5)
    make_review(session, author, restaurant, rating=4)
    make_review(session, author, restaurant, rating=4)

    [item] = client.get(URL).json()
    assert item["avg_price"] == "125.50"
    assert item["rating"] == 4.3
    assert item["reviews_count"] == 3
    assert item["delivery_minutes"] == 32
    assert item["cuisine"] == {"slug": "italian", "name": "Italian"}
    assert item["is_favorite"] is False


def test_restaurant_without_dishes_or_reviews(session, client):
    make_restaurant(session)
    [item] = client.get(URL).json()
    assert item["avg_price"] is None and item["rating"] is None and item["reviews_count"] == 0
    assert client.get(URL, params={"max_price": 1000}).json() == []
    assert client.get(URL, params={"min_rating": 1}).json() == []


def test_min_rating(session, client):
    good, bad = make_restaurant(session, name="Good"), make_restaurant(session, name="Bad")
    author = make_user(session)
    make_review(session, author, good, rating=5)
    make_review(session, author, bad, rating=2)
    assert names(client.get(URL, params={"min_rating": 4})) == {"Good"}


def test_delivery_time_uses_given_point(session, client):
    make_restaurant(session, lat=49.8397, lng=24.0297, prep_minutes=20)
    near = client.get(URL, params={"lat": 49.8397, "lng": 24.0297}).json()[0]
    far = client.get(URL, params={"lat": 49.90, "lng": 24.10}).json()[0]
    assert near["delivery_minutes"] == 20
    assert far["delivery_minutes"] > 40


def test_inactive_restaurant_hidden(session, client):
    restaurant = make_restaurant(session, is_active=False)
    assert client.get(URL).json() == []
    assert client.get(f"{URL}/{restaurant.id}").status_code == 404
    assert client.get(f"{URL}/{restaurant.id}/menu").status_code == 404


def test_details_menu_and_reviews(session, client):
    restaurant = make_restaurant(session, name="Alfa")
    make_dish(session, restaurant, name="Піца", price="185", category="Піца")
    make_dish(session, restaurant, name="Суп", price="95", category="Супи", is_available=False)
    make_review(session, make_user(session, full_name="Анна Коваль"), restaurant, rating=5, text="Супер")

    assert client.get(f"{URL}/{restaurant.id}").json()["name"] == "Alfa"
    menu = client.get(f"{URL}/{restaurant.id}/menu").json()
    assert [(d["name"], d["price"], d["is_available"]) for d in menu] == [
        ("Піца", "185.00", True),
        ("Суп", "95.00", False),
    ]
    [review] = client.get(f"{URL}/{restaurant.id}/reviews").json()
    assert review["rating"] == 5 and review["text"] == "Супер"
    assert review["author"] == "Анна К."
    assert "email" not in str(review)


def test_unknown_restaurant(client):
    assert client.get(f"{URL}/999").status_code == 404


def test_favorite_flag_for_logged_in_user(session, client, login_as):
    restaurant = make_restaurant(session)
    user = make_user(session)
    session.add(FavoriteRow(user_id=user.id, restaurant_id=restaurant.id))
    session.commit()

    assert login_as(user).get(URL).json()[0]["is_favorite"] is True
    assert client.get(URL).json()[0]["is_favorite"] is False


def test_invalid_session_does_not_block_catalog(session, client):
    make_restaurant(session)
    client.cookies.set("access_token", "garbage")
    assert client.get(URL).status_code == 200


def test_cuisines(session, client):
    make_restaurant(session, cuisine="japanese")
    make_restaurant(session, cuisine="italian")
    assert [c["slug"] for c in client.get("/api/v1/cuisines").json()] == ["italian", "japanese"]


def test_query_validation(client):
    assert client.get(URL, params={"lat": 49.8}).status_code == 422
    assert client.get(URL, params={"min_rating": 6}).status_code == 422
    assert client.get(URL, params={"max_price": -1}).status_code == 422
