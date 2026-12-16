from decimal import Decimal

from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.models import Category, Listing
from app.schemas.listing import ListingCreate
from app.services.listing_service import ListingService

FIELDS = [
    {"key": "make", "label": "Марка", "type": "str", "required": True, "in_title": True},
    {"key": "model", "label": "Модель", "type": "str", "required": True, "in_title": True},
    {"key": "year", "label": "Год", "type": "int", "min": 1950, "max": 2027, "required": True, "in_title": True},
    {"key": "km", "label": "Пробег", "type": "int", "min": 0, "max": 2_000_000, "required": True},
    {"key": "gb", "label": "Коробка", "type": "enum", "values": ["Автомат", "Механика"]},
    {"key": "fuel", "label": "Топливо", "type": "enum", "values": ["Бензин", "Дизель", "Гибрид"]},
    {"key": "body", "label": "Кузов", "type": "enum", "values": ["Седан", "Внедорожник", "Хэтчбек"]},
]

CARS = [
    ("BMW", "320", "Седан", "Дизель", 2014, 22000),
    ("BMW", "X5", "Внедорожник", "Дизель", 2015, 38000),
    ("Mercedes", "E220", "Седан", "Дизель", 2014, 31000),
    ("Mercedes", "GLE", "Внедорожник", "Бензин", 2016, 55000),
    ("Toyota", "Prius", "Хэтчбек", "Гибрид", 2013, 17000),
    ("Toyota", "Camry", "Седан", "Бензин", 2015, 25000),
    ("Toyota", "RAV4", "Внедорожник", "Гибрид", 2017, 36000),
    ("Hyundai", "Elantra", "Седан", "Бензин", 2015, 16000),
    ("Hyundai", "Tucson", "Внедорожник", "Дизель", 2016, 26000),
    ("Kia", "Rio", "Хэтчбек", "Бензин", 2014, 11000),
    ("Kia", "Sportage", "Внедорожник", "Бензин", 2016, 24000),
    ("Volkswagen", "Golf", "Хэтчбек", "Бензин", 2013, 14000),
]
CITIES = ["Баку", "Сумгаит", "Гянджа", "Мингечевир"]


def main() -> None:
    with SessionLocal() as db:
        cat = db.scalar(select(Category).where(Category.slug == "cars"))
        if cat is None:
            cat = Category(slug="cars", title="Авто", fields=FIELDS)
            db.add(cat)
            db.commit()

        count = db.scalar(
            select(func.count()).select_from(Listing).where(Listing.category_id == cat.id)
        )
        if count:
            print(f"В категории уже {count} объявлений, пропускаю")
            return

        service = ListingService(db)
        for n, (make, model, body, fuel, year, price) in enumerate(CARS):
            for i in range(3):
                service.create(ListingCreate(
                    category="cars",
                    description="Тестовое объявление",
                    price=Decimal(price + 4000 * i),
                    city=CITIES[(n + i) % 4],
                    attrs={
                        "make": make, "model": model, "body": body, "fuel": fuel,
                        "year": year + 2 * i, "km": 190_000 - 55_000 * i,
                        "gb": "Механика" if i == 0 and n % 3 == 2 else "Автомат",
                    },
                ))
        print(f"Готово: {len(CARS) * 3} объявлений")


if __name__ == "__main__":
    main()