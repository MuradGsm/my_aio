"""Тестовые объявления о недвижимости. Все выдуманы и помечены «ТЕСТ»: только для разработки.

    python -m scripts.seed_realty           добавить (старые тестовые сначала удаляются)
    python -m scripts.seed_realty --delete  только удалить
"""
import random
import sys

from sqlalchemy import delete

from app.core import cache
from app.core.db import SessionLocal
from app.models import Listing
from app.schemas.listing import ListingCreate
from app.services.listing_service import ListingService

MARK = "ТЕСТ"
NOTE = "Тестовое объявление для разработки. Объект выдуман."

# (район, метро, посёлок, широта, долгота, цена продажи за м², AZN). Точки и цены условные.
PLACES = [
    ("Ясамальский", "Элмляр Академиясы", "Ени Ясамал", 40.375, 49.815, 2100),
    ("Наримановский", "Гянджлик", None, 40.400, 49.852, 2600),
    ("Насиминский", "28 Мая", None, 40.380, 49.848, 2900),
    ("Низаминский", "Нефтчиляр", None, 40.411, 49.943, 1600),
    ("Хатаинский", "Ахмедлы", None, 40.385, 49.954, 1700),
    ("Бинагадинский", "Азадлыг проспекти", "Расулзаде", 40.426, 49.842, 1400),
]


def rows():
    rnd = random.Random(1)  # одни и те же данные при каждом запуске

    def near(lat, lon):
        return round(lat + rnd.uniform(-0.006, 0.006), 6), round(lon + rnd.uniform(-0.006, 0.006), 6)

    def make(place, attrs, price, landmark=None):
        district, metro, settlement, lat, lon, _ = place
        lat, lon = near(lat, lon)
        return {
            "price": round(price, -1), "metro": metro, "settlement": settlement, "landmark": landmark,
            "lat": lat, "lon": lon, "attrs": attrs | {"district": district},
        }

    areas = {1: 40, 2: 62, 3: 88}
    for rooms, base in areas.items():
        for i, place in enumerate(PLACES):
            area = base + rnd.randint(-5, 5)
            floors = rnd.choice([9, 12, 16])
            flat = {
                "prop_type": "Квартира", "rooms": rooms, "area": area, "floors_total": floors,
                "floor": rnd.randint(1, floors), "building": rnd.choice(["Новостройка", "Вторичка"]),
                "repair": rnd.choice(["Средний", "Хороший", "Отличный"]),
            }
            yield make(place, flat | {"deal": "Продажа", "documents": rnd.choice(["Купчая (выписка)", "Договор"]),
                                      "mortgage": i % 2 == 0}, area * place[5] * rnd.uniform(0.9, 1.1))
            yield make(place, flat | {"deal": "Аренда", "furnished": True},
                       area * place[5] * 0.005 * rnd.uniform(0.9, 1.1), "рядом школа" if i % 3 == 0 else None)
            if rooms == 2:
                yield make(place, flat | {"deal": "Посуточно", "furnished": True}, rnd.randint(50, 120))

    for place in PLACES:
        area, sot = rnd.randint(100, 220), rnd.randint(3, 8)
        yield make(place, {"prop_type": "Дом / дача", "deal": "Продажа", "rooms": rnd.randint(3, 6),
                           "area": area, "sot": sot, "utilities": ["Газ", "Свет", "Вода"]},
                   area * place[5] * 0.8)
        yield make(place, {"prop_type": "Участок", "deal": "Продажа", "sot": sot,
                           "land_purpose": "Строительство"}, sot * rnd.randint(8000, 20000))
        yield make(place, {"prop_type": "Коммерческая", "deal": "Аренда", "area": area,
                           "commercial_type": rnd.choice(["Офис", "Магазин"])}, area * rnd.randint(8, 20))
        yield make(place, {"prop_type": "Гараж", "deal": "Продажа", "area": rnd.randint(15, 30)},
                   rnd.randint(6000, 15000))


def main() -> None:
    with SessionLocal() as db:
        # удаляются только объявления без владельца с пометкой ТЕСТ: настоящие не трогаем
        old = db.execute(delete(Listing).where(Listing.owner_id.is_(None), Listing.title.startswith(f"{MARK} ")))
        db.commit()
        print(f"Удалено тестовых: {old.rowcount}")
        cache.invalidate_listings()
        if "--delete" in sys.argv:
            return
        service = ListingService(db)
        n = 0
        for row in rows():
            a = row["attrs"]
            size = f"{a['rooms']}-комн. {a['area']} м²" if "rooms" in a else f"{a.get('sot', a.get('area'))} {'сот.' if 'sot' in a else 'м²'}"
            title = f"{MARK} {a['prop_type']}, {a['deal'].lower()}, {size}"
            service.create(ListingCreate(category="realty", city="Баку", title=title, description=NOTE, **row))
            n += 1
        print(f"Добавлено: {n}")


if __name__ == "__main__":
    main()
