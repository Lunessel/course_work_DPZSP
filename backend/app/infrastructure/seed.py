"""Demo data. Safe to run many times: rows are looked up by a unique key first."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import Role
from app.infrastructure.models import (
    AddressRow,
    CourierProfileRow,
    CuisineRow,
    DishRow,
    LoyaltyAccountRow,
    RestaurantRow,
    SettingsRow,
    UserRow,
)
from app.infrastructure.security import hash_password

DEMO_PASSWORD = "Passw0rd!"

CUISINES = [("italian", "Італійська"), ("japanese", "Японська"), ("ukrainian", "Українська")]

# (name, cuisine, address, lat, lng, prep minutes, description, dishes)
RESTAURANTS = [
    (
        "Траттория «Оливка»", "italian", "вул. Галицька, 12", 49.8410, 24.0320, 20,
        "Піца з дров'яної печі та домашня паста.",
        [
            ("Маргарита", "Піца", "185", "Томати, моцарела, базилік"),
            ("Чотири сири", "Піца", "235", "Моцарела, горгонзола, пармезан, емменталь"),
            ("Карбонара", "Паста", "210", "Спагеті, гуанчале, жовток, пекоріно"),
            ("Лазанья болоньєзе", "Паста", "245", "Яловичий рагу, бешамель"),
            ("Тірамісу", "Десерти", "120", "Маскарпоне, савоярді, кава"),
        ],
    ),
    (
        "Pasta Fresca", "italian", "вул. Городоцька, 45", 49.8365, 24.0075, 25,
        "Свіжа паста щодня.",
        [
            ("Фетучіні Альфредо", "Паста", "220", "Вершковий соус, пармезан"),
            ("Пене арабьята", "Паста", "175", "Гострий томатний соус"),
            ("Різото з грибами", "Основні", "230", "Арборіо, білі гриби"),
            ("Брускета з томатами", "Закуски", "95", "Чіабата, томати, базилік"),
            ("Панакота", "Десерти", "110", "Ягідний соус"),
        ],
    ),
    (
        "Сакура", "japanese", "просп. Свободи, 8", 49.8430, 24.0270, 30,
        "Суші та роли від японського шефа.",
        [
            ("Філадельфія", "Роли", "320", "Лосось, вершковий сир, огірок"),
            ("Каліфорнія", "Роли", "260", "Краб, авокадо, ікра масаго"),
            ("Суші з лососем", "Суші", "140", "2 шт."),
            ("Місо-суп", "Супи", "95", "Тофу, вакаме, зелена цибуля"),
            ("Моті", "Десерти", "90", "Полуниця"),
        ],
    ),
    (
        "Ramen Lab", "japanese", "вул. Шевченка, 60", 49.8480, 24.0010, 20,
        "Рамен на кістковому бульйоні.",
        [
            ("Тонкоцу рамен", "Рамен", "265", "Свинячий бульйон, чашу, яйце"),
            ("Шою рамен", "Рамен", "245", "Соєвий бульйон, курка"),
            ("Гьоза", "Закуски", "135", "6 шт., свинина"),
            ("Едамаме", "Закуски", "85", "Морська сіль"),
            ("Матча-чізкейк", "Десерти", "115", "Зелений чай матча"),
        ],
    ),
    (
        "Хата «Смаколик»", "ukrainian", "вул. Личаківська, 30", 49.8385, 24.0480, 25,
        "Домашня українська кухня.",
        [
            ("Борщ з пампушками", "Супи", "135", "Сметана, часникові пампушки"),
            ("Вареники з картоплею", "Основні", "120", "Смажена цибуля, сметана"),
            ("Деруни", "Основні", "125", "Сметана"),
            ("Голубці", "Основні", "155", "Томатний соус"),
            ("Сирники", "Десерти", "115", "Сметана, варення"),
        ],
    ),
    (
        "Галицька кухня", "ukrainian", "вул. Наукова, 7", 49.8130, 24.0230, 30,
        "Страви за старими галицькими рецептами.",
        [
            ("Бануш з бринзою", "Основні", "175", "Кукурудзяна крупа, шкварки"),
            ("Деруни з грибами", "Основні", "150", "Грибний соус"),
            ("Юшка з білих грибів", "Супи", "140", "Білі гриби"),
            ("Пляцок «Шарлотка»", "Десерти", "85", "Яблука, кориця"),
            ("Узвар", "Напої", "45", "Сухофрукти"),
        ],
    ),
]

COURIERS = [("courier1@example.com", "Кур'єр Остап", 49.8420, 24.0310),
            ("courier2@example.com", "Кур'єр Марта", 49.8350, 24.0150)]


def ensure_settings(session: Session) -> SettingsRow:
    settings = session.get(SettingsRow, 1)
    if settings is None:
        settings = SettingsRow(id=1)
        session.add(settings)
        session.flush()
        session.refresh(settings)
    return settings


def _user(session: Session, email: str, full_name: str, role: Role, password_hash: str) -> UserRow:
    user = session.scalar(select(UserRow).where(UserRow.email == email))
    if user is None:
        user = UserRow(
            email=email, full_name=full_name, phone="+380500000000",
            role=role, password_hash=password_hash,
        )
        session.add(user)
        session.flush()
    return user


def _cuisines(session: Session) -> dict[str, CuisineRow]:
    result = {}
    for slug, name in CUISINES:
        cuisine = session.scalar(select(CuisineRow).where(CuisineRow.slug == slug))
        if cuisine is None:
            cuisine = CuisineRow(slug=slug, name=name)
            session.add(cuisine)
            session.flush()
        result[slug] = cuisine
    return result


def _restaurants(session: Session, password_hash: str) -> None:
    cuisines = _cuisines(session)
    for n, (name, slug, address, lat, lng, prep, description, dishes) in enumerate(RESTAURANTS, 1):
        manager = _user(session, f"manager{n}@example.com", f"Менеджер {n}", Role.MANAGER, password_hash)
        restaurant = session.scalar(select(RestaurantRow).where(RestaurantRow.manager_id == manager.id))
        if restaurant is not None:
            continue
        restaurant = RestaurantRow(
            name=name, cuisine_id=cuisines[slug].id, manager_id=manager.id, address=f"Львів, {address}",
            lat=lat, lng=lng, prep_minutes=prep, description=description,
        )
        restaurant.dishes = [
            DishRow(name=dish, category=category, price=Decimal(price), description=text)
            for dish, category, price, text in dishes
        ]
        session.add(restaurant)
        session.flush()


def run(session: Session) -> None:
    password_hash = hash_password(DEMO_PASSWORD)
    ensure_settings(session)
    _user(session, "admin@example.com", "Адміністратор", Role.ADMIN, password_hash)
    _restaurants(session, password_hash)

    for email, name, lat, lng in COURIERS:
        courier = _user(session, email, name, Role.COURIER, password_hash)
        if courier.courier_profile is None:
            session.add(CourierProfileRow(user_id=courier.id, lat=lat, lng=lng))

    client = _user(session, "client@example.com", "Клієнт Андрій", Role.CLIENT, password_hash)
    if session.scalar(select(LoyaltyAccountRow).where(LoyaltyAccountRow.user_id == client.id)) is None:
        session.add(LoyaltyAccountRow(user_id=client.id))
        session.add(AddressRow(user_id=client.id, label="Дім", text="Львів, вул. Зелена, 20",
                               lat=49.8320, lng=24.0420))
    session.commit()


if __name__ == "__main__":
    from app.infrastructure.db import SessionLocal

    with SessionLocal() as db:
        run(db)
    print("Seed data is ready")
