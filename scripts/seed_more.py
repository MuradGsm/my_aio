"""Тестовые объявления для недвижимости, товаров, услуг и работы (для ручной проверки поиска и агента).
Сначала: python update_fields.py. Объявления создаются через тот же ListingService, то есть с валидацией.
Повторный запуск ничего не добавляет, если в категории уже есть объявления."""
from decimal import Decimal

from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.models import Category, Listing
from app.schemas.listing import ListingCreate
from app.services.listing_service import ListingService

# (цена, город, атрибуты, описание). Цена: число, None = «договорная», "none" = цена не применяется.
SAMPLES: dict[str, list[tuple[int | str | None, str, dict, str]]] = {
    "realty": [
        (185000, "Баку", {"prop_type": "Квартира", "deal": "Продажа", "district": "Ясамальский", "rooms": 3, "area": 85,
                          "floor": 7, "floors_total": 16, "building": "Новостройка", "baths": 2, "repair": "Отличный",
                          "documents": "Купчая (выписка)", "mortgage": True, "seller_type": "Собственник"}, "Светлая квартира рядом с метро"),
        (72000, "Сумгаит", {"prop_type": "Квартира", "deal": "Продажа", "rooms": 2, "area": 55, "floor": 3, "floors_total": 9,
                            "building": "Вторичка", "repair": "Средний", "documents": "Купчая (выписка)", "seller_type": "Маклер"}, ""),
        (700, "Баку", {"prop_type": "Квартира", "deal": "Аренда", "district": "Насиминский", "rooms": 2, "area": 60, "floor": 4,
                       "floors_total": 12, "furnished": True, "repair": "Хороший", "seller_type": "Собственник"}, "Сдаётся на длительный срок"),
        (80, "Баку", {"prop_type": "Квартира", "deal": "Посуточно", "district": "Сабаильский", "rooms": 1, "area": 40,
                      "furnished": True, "seller_type": "Агентство"}, ""),
        (320000, "Баку", {"prop_type": "Дом / дача", "deal": "Продажа", "district": "Хазарский", "rooms": 5, "area": 180, "sot": 6,
                          "floors_total": 2, "baths": 2, "repair": "Хороший", "utilities": ["Газ", "Свет", "Вода"],
                          "documents": "Купчая (выписка)", "mortgage": False, "seller_type": "Собственник"}, "Дом с участком у моря"),
        (36000, "Гянджа", {"prop_type": "Участок", "deal": "Продажа", "sot": 5.5, "land_purpose": "Строительство",
                           "utilities": ["Свет"], "documents": "Купчая (выписка)", "seller_type": "Собственник"}, ""),
        (None, "Мингечевир", {"prop_type": "Участок", "deal": "Продажа", "sot": 100, "land_purpose": "Сельское хозяйство",
                              "documents": "Договор", "barter": True, "seller_type": "Собственник"}, "Цена договорная"),
        (2500, "Баку", {"prop_type": "Коммерческая", "deal": "Аренда", "commercial_type": "Офис", "area": 120, "floor": 3,
                        "floors_total": 9, "repair": "Хороший", "seller_type": "Агентство"}, ""),
        (150000, "Баку", {"prop_type": "Коммерческая", "deal": "Продажа", "commercial_type": "Магазин", "area": 60, "floor": 1,
                          "floors_total": 9, "documents": "Купчая (выписка)", "seller_type": "Собственник"}, ""),
        (14000, "Сумгаит", {"prop_type": "Гараж", "deal": "Продажа", "area": 18, "seller_type": "Собственник"}, ""),
        (420000, "Баку", {"prop_type": "Квартира", "deal": "Продажа", "district": "Хатаинский", "rooms": 4, "area": 130, "floor": 12,
                          "floors_total": 18, "building": "Новостройка", "baths": 2, "repair": "Отличный", "documents": "Купчая (выписка)",
                          "mortgage": True, "seller_type": "Застройщик"}, ""),
        (450, "Гянджа", {"prop_type": "Квартира", "deal": "Аренда", "rooms": 1, "area": 38, "floor": 2, "floors_total": 5,
                         "furnished": False, "seller_type": "Собственник", "negotiable": True}, ""),
    ],
    "goods": [
        (2300, "Баку", {"kind": "Телефоны и планшеты", "name": "iPhone 15 Pro 256GB", "brand": "Apple", "condition": "Новое", "color": "Чёрный",
                        "storage_gb": 256, "ram_gb": 8, "warranty": True, "delivery": True, "credit": True, "seller_type": "Магазин"}, ""),
        (1100, "Баку", {"kind": "Телефоны и планшеты", "name": "Samsung Galaxy S23", "brand": "Samsung", "condition": "Б/у", "color": "Серый",
                        "storage_gb": 128, "ram_gb": 8, "negotiable": True, "seller_type": "Частное лицо"}, "Состояние отличное"),
        (1900, "Баку", {"kind": "Компьютеры и ноутбуки", "name": "MacBook Air M2", "brand": "Apple", "condition": "Новое", "storage_gb": 512,
                        "ram_gb": 8, "warranty": True, "seller_type": "Магазин"}, ""),
        (900, "Гянджа", {"kind": "ТВ, аудио и фото", "name": "Телевизор Sony 55 дюймов", "brand": "Sony", "condition": "Б/у", "delivery": True,
                         "seller_type": "Частное лицо"}, ""),
        (650, "Сумгаит", {"kind": "Бытовая техника", "name": "Стиральная машина LG 7 кг", "brand": "LG", "condition": "Б/у", "seller_type": "Частное лицо"}, ""),
        (45, "Баку", {"kind": "Одежда и обувь", "name": "Вечернее платье", "condition": "Б/у", "size": "M", "gender": "Женское", "color": "Красный",
                      "seller_type": "Частное лицо"}, ""),
        (800, "Баку", {"kind": "Мебель и интерьер", "name": "Угловой диван", "condition": "Б/у", "color": "Серый", "negotiable": True,
                       "delivery": True, "seller_type": "Частное лицо"}, ""),
        (250, "Мингечевир", {"kind": "Детские товары", "name": "Детская коляска 2 в 1", "brand": "Chicco", "condition": "Б/у", "seller_type": "Частное лицо"}, ""),
        (300, "Баку", {"kind": "Спорт, хобби и книги", "name": "Горный велосипед 27.5", "condition": "Новое", "color": "Синий", "seller_type": "Магазин"}, ""),
        (180, "Сумгаит", {"kind": "Запчасти и автотовары", "name": "Комплект зимних шин R16", "condition": "Б/у", "barter": True, "seller_type": "Частное лицо"}, ""),
        (110, "Баку", {"kind": "Оборудование и инструменты", "name": "Перфоратор Makita", "brand": "Makita", "condition": "Новое", "warranty": True,
                       "seller_type": "Магазин"}, ""),
        (400, "Гянджа", {"kind": "Животные", "name": "Щенок лабрадора", "seller_type": "Частное лицо"}, "Привит, с документами"),
    ],
    "services": [
        (20, "Баку", {"service_type": "Ремонт и строительство", "name": "Электрик, любые работы", "price_unit": "За час", "provider_type": "Частный мастер",
                      "experience": 8, "schedule": "Ежедневно", "visit": True,
                      "items": ["Розетка от 5 AZN", "Замена проводки от 25 AZN", "Диагностика 10 AZN"]}, ""),
        (280, "Баку", {"service_type": "Ремонт и строительство", "name": "Ремонт квартир под ключ", "price_unit": "За м²", "provider_type": "Компания / бригада",
                       "warranty": True, "visit": True}, ""),
        (30, "Баку", {"service_type": "Грузоперевозки и переезд", "name": "Грузчики и перевозка мебели", "price_unit": "За час", "schedule": "Круглосуточно",
                      "urgent": True}, ""),
        (20, "Баку", {"service_type": "Репетиторы и обучение", "name": "Репетитор по математике", "price_unit": "За час", "experience": 5, "online": True}, ""),
        (3, "Сумгаит", {"service_type": "Уборка и клининг", "name": "Уборка после ремонта", "price_unit": "За м²", "provider_type": "Компания / бригада"}, ""),
        (None, "Баку", {"service_type": "Эвакуатор", "name": "Эвакуатор по городу и району", "schedule": "Круглосуточно", "visit": True}, "Цена по расстоянию"),
        (150, "Баку", {"service_type": "Фото и видео", "name": "Фотограф на мероприятия", "price_unit": "За услугу", "experience": 4}, ""),
        (25, "Гянджа", {"service_type": "Красота и здоровье", "name": "Маникюр на дому", "price_unit": "За услугу", "visit": True, "schedule": "По записи"}, ""),
    ],
    "jobs": [
        (600, "Баку", {"offer_type": "Вакансия", "position": "Официант", "job_category": "Рестораны и туризм", "employment": "Полный день", "salary_to": 700,
                       "schedule": "2/2", "benefits": ["Питание", "Форма", "Официальное оформление"], "experience": "Без опыта", "education": "Среднее",
                       "age_from": 19, "age_to": 30, "languages": ["Азербайджанский", "Русский"], "employer_type": "Компания", "company": "Demo Restaurant",
                       "link": "demo-restaurant.example/vacancy"}, ""),
        (1200, "Баку", {"offer_type": "Вакансия", "position": "Бухгалтер", "job_category": "Бухгалтерия и финансы", "employment": "Полный день", "schedule": "5/2",
                        "experience": "3–5 лет", "education": "Высшее", "employer_type": "Компания", "company": "Demo MMC"}, "Знание 1С"),
        (650, "Сумгаит", {"offer_type": "Вакансия", "position": "Охранник", "job_category": "Безопасность и охрана", "employment": "Сменный график", "schedule": "2/2",
                          "gender": "Мужской", "age_from": 21, "age_to": 45, "employer_type": "Компания"}, ""),
        (700, "Баку", {"offer_type": "Вакансия", "position": "Курьер", "job_category": "Транспорт и логистика", "employment": "Сменный график", "salary_to": 1000,
                       "experience": "Без опыта", "benefits": ["Бонусы", "Транспорт"], "employer_type": "Компания"}, ""),
        (2500, "Баку", {"offer_type": "Вакансия", "position": "Python-разработчик", "job_category": "IT и интернет", "employment": "Удалённо", "salary_to": 4000,
                        "experience": "1–3 года", "languages": ["Английский"], "employer_type": "Компания"}, ""),
        (500, "Гянджа", {"offer_type": "Вакансия", "position": "Продавец-консультант", "job_category": "Продажи и торговля", "employment": "Полный день",
                         "schedule": "6/1", "gender": "Женский", "employer_type": "Частное лицо"}, ""),
        (None, "Баку", {"offer_type": "Вакансия", "position": "Преподаватель английского", "job_category": "Образование", "employment": "Неполный день",
                        "education": "Высшее", "employer_type": "Компания"}, "Зарплата по результатам собеседования"),
        (900, "Баку", {"offer_type": "Резюме", "position": "Бухгалтер", "job_category": "Бухгалтерия и финансы", "employment": "Полный день", "age": 32,
                       "experience": "3–5 лет", "education": "Высшее", "languages": ["Азербайджанский", "Русский"]}, ""),
        (None, "Сумгаит", {"offer_type": "Резюме", "position": "Водитель", "job_category": "Транспорт и логистика", "employment": "Полный день", "age": 41,
                           "experience": "Более 5 лет", "gender": "Мужской"}, "Есть категория B, C"),
        (500, "Баку", {"offer_type": "Резюме", "position": "Официант", "job_category": "Рестораны и туризм", "employment": "Сменный график", "age": 24,
                       "experience": "До 1 года", "languages": ["Азербайджанский", "Английский"]}, ""),
    ],
    "orgs": [
        ("none", "Баку", {"org_type": "Банк", "name": "Банк «Каспий Капитал»", "link": "kaspiycapital.example", "branches": 42, "hours": "Круглосуточно",
                          "online": True, "items": ["Кредит наличными", "Вклад", "Карта с кэшбэком"]}, "Розничный и бизнес-банкинг"),
        ("none", "Баку", {"org_type": "Страхование", "name": "Страховая компания «Гарант»", "link": "garant-sigorta.example", "branches": 9, "online": True,
                          "items": ["ОСАГО", "КАСКО", "Путешествия", "Здоровье"]}, ""),
        ("none", "Баку", {"org_type": "Бренд", "name": "Sahil Home", "link": "sahilhome.example", "branches": 5, "items": ["Диваны", "Кровати", "Кухни"]}, "Мебель и товары для дома"),
        ("none", "Гянджа", {"org_type": "Клиника", "name": "Клиника «Здоровье»", "link": "https://zdorovie-clinic.example/about", "hours": "Пн–Сб 9:00–19:00"}, ""),
    ],
    "food": [
        ("none", "Баку", {"venue_type": "Ресторан", "name": "Ресторан «Тендир»", "link": "tendir.example/menu", "cuisine": ["Азербайджанская"], "avg_check": 35,
                          "hours": "12:00–24:00", "address": "Ичеришехер", "features": ["Веранда", "Бронь", "Банкеты"]}, "Блюда на казане и мангале"),
        ("none", "Баку", {"venue_type": "Кофейня", "name": "Кофейня «Утро»", "link": "utro-cafe.example", "cuisine": ["Европейская"], "avg_check": 9,
                          "hours": "08:00–22:00", "features": ["Wi-Fi", "С собой"]}, "Свежая выпечка каждое утро"),
        ("none", "Гянджа", {"venue_type": "Пиццерия", "name": "Пиццерия «Форно»", "link": "forno-ganja.example", "cuisine": ["Итальянская"], "avg_check": 14,
                            "features": ["Доставка", "Детское меню"]}, ""),
        ("none", "Шеки", {"venue_type": "Кафе", "name": "Кафе «Пити»", "link": "piti-sheki.example", "cuisine": ["Азербайджанская"], "avg_check": 12}, ""),
        ("none", "Сумгаит", {"venue_type": "Доставка еды", "name": "Суши-бар «Токио»", "link": "tokyo-sumgait.example", "cuisine": ["Японская"], "avg_check": 20,
                             "features": ["Доставка"]}, ""),
    ],
    "places": [
        (85, "Губа", {"place_type": "Отель", "name": "Отель «Горный воздух»", "price_unit": "За ночь", "stars": 4, "rooms": 24, "breakfast": True, "parking": True,
                      "family": True, "link": "gornyvozduh.example", "season": "Круглый год",
                      "near": ["Аквапарк «Лазурь», 7 км", "Водопад, 12 км", "Центр Губы, 5 км"]}, "Тихое место на склоне, рядом лес и тропы"),
        (20, "Губа", {"place_type": "Аквапарк", "name": "Аквапарк «Лазурь»", "price_unit": "За вход", "family": True, "season": "Лето", "hours": "10:00–19:00",
                      "amenities": ["Бассейн", "Детская площадка", "Кафе"], "link": "lazur-park.example"}, ""),
        ("none", "Губа", {"place_type": "Зона отдыха", "name": "Зона отдыха «Сосновая роща»", "free": True, "family": True, "parking": True,
                          "amenities": ["Мангалы", "Беседки", "Детская площадка"]}, "Лучше приезжать до полудня"),
        ("none", "Губа", {"place_type": "Природа и тропы", "name": "Водопады и смотровая площадка", "free": True, "season": "Апрель – октябрь",
                          "near": ["Зона отдыха «Сосновая роща», 6 км"]}, "Удобная обувь обязательна"),
        (110, "Шеки", {"place_type": "Отель", "name": "Бутик-отель «Старый город»", "price_unit": "За ночь", "stars": 4, "rooms": 12, "breakfast": True, "parking": True,
                       "link": "oldtown-sheki.example"}, "Исторический дом с двором"),
        (70, "Лахыдж", {"place_type": "Гостевой дом", "name": "Эко-отель в Лахыдже", "price_unit": "За ночь", "rooms": 8, "breakfast": True, "pets": True,
                        "link": "ecolahij.example"}, "Деревянные домики на склоне"),
        (30, "Хачмаз", {"place_type": "База отдыха", "name": "База отдыха «Каспий»", "price_unit": "За вход", "season": "Лето", "family": True,
                        "amenities": ["Пляж", "Беседки", "Прокат"]}, ""),
        (55, "Габала", {"place_type": "Гостевой дом", "name": "Гостевой дом «Чинар»", "price_unit": "За ночь", "rooms": 6, "breakfast": True, "parking": True}, ""),
    ],
}


def to_create(slug: str, price, city: str, attrs: dict, description: str) -> ListingCreate:
    if price == "none":
        price_type, price = "none", None
    elif price is None:
        price_type = "negotiable"
    else:
        price_type, price = "fixed", Decimal(price)
    return ListingCreate(category=slug, description=description, city=city, attrs=attrs, price=price, price_type=price_type)


def main() -> None:
    with SessionLocal() as db:
        service = ListingService(db)
        for slug, rows in SAMPLES.items():
            cat = db.scalar(select(Category).where(Category.slug == slug))
            if cat is None:
                print(f"{slug}: категории нет в базе, сначала python update_fields.py")
                continue
            count = db.scalar(select(func.count()).select_from(Listing).where(Listing.category_id == cat.id))
            if count:
                print(f"{slug}: уже {count} объявлений, пропускаю")
                continue
            for price, city, attrs, description in rows:
                service.create(to_create(slug, price, city, attrs, description))
            print(f"{slug}: добавлено {len(rows)}")


if __name__ == "__main__":
    main()