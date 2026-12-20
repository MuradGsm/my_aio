"""Поля категории «Отдых и места»: отели, аквапарки, зоны отдыха, достопримечательности.

Цена необязательна: за ночь или за вход, либо «бесплатно» (free). Условные поля для отелей (show_if).
После изменений запусти update_fields.py.
"""
from ._base import apply_az, field

MAIN, HOTEL, INFO = "Основное", "Размещение", "О месте"

TYPES = [
    "Отель", "Хостел", "Гостевой дом", "Аквапарк", "Зона отдыха", "База отдыха",
    "Достопримечательность", "Природа и тропы", "Развлечения",
]
STAY = ["Отель", "Хостел", "Гостевой дом"]

FIELDS = [
    field("place_type", "Тип места", "enum", MAIN, values=TYPES, required=True),
    field("name", "Название", "str", MAIN, required=True, in_title=True, max_len=100, no_filter=True),
    field("price_unit", "Цена указана", "enum", MAIN, values=["За ночь", "За вход", "За человека"]),
    field("free", "Бесплатно", "bool", MAIN),
    field("link", "Ссылка (необязательно)", "url", MAIN),

    field("stars", "Звёзд", "int", HOTEL, min=1, max=5, show_if={"place_type": ["Отель"]}),
    field("rooms", "Номеров", "int", HOTEL, min=1, max=2000, show_if={"place_type": STAY}),
    field("breakfast", "Завтрак включён", "bool", HOTEL, show_if={"place_type": STAY}),
    field("pets", "Можно с животными", "bool", HOTEL, show_if={"place_type": STAY}),

    field("family", "Подходит для семей", "bool", INFO),
    field("parking", "Парковка", "bool", INFO),
    field("season", "Сезон", "enum", INFO, values=["Круглый год", "Лето", "Зима", "Апрель – октябрь"]),
    field("hours", "Часы работы", "str", INFO, max_len=40, no_filter=True),
    field("amenities", "Что есть", "multi", INFO, values=[
        "Бассейн", "Спа", "Мангалы", "Беседки", "Детская площадка", "Пляж", "Прокат", "Кафе", "Wi-Fi",
    ]),
    field("near", "Что рядом", "list", INFO, max_len=80, max_items=8),
]

AZ = {
    "place_type": ("Yerin növü", ["Otel", "Hostel", "Qonaq evi", "Akvapark", "İstirahət zonası", "İstirahət bazası", "Görməli yer", "Təbiət və cığırlar", "Əyləncə"]),
    "name": ("Ad",),
    "price_unit": ("Qiymət göstərilib", ["Gecəyə", "Girişə", "Nəfər üçün"]),
    "free": ("Pulsuz",),
    "link": ("Keçid (məcburi deyil)",),
    "stars": ("Ulduz sayı",),
    "rooms": ("Nömrə sayı",),
    "breakfast": ("Səhər yeməyi daxildir",),
    "pets": ("Heyvanlarla olar",),
    "family": ("Ailələr üçün",),
    "parking": ("Parklama",),
    "season": ("Mövsüm", ["Il boyu", "Yay", "Qış", "Aprel – oktyabr"]),
    "hours": ("İş saatları",),
    "amenities": ("İmkanlar", ["Hovuz", "Spa", "Manqal", "Çardaq", "Uşaq meydançası", "Çimərlik", "Kirayə", "Kafe", "Wi-Fi"]),
    "near": ("Yaxınlıqda",),
}
GROUP_AZ = {MAIN: "Əsas", HOTEL: "Yerləşdirmə", INFO: "Yer haqqında"}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "places", "title": "Отдых и места", "fields": FIELDS, "price_types": ["fixed", "none"], "title_az": "İstirahət və məkanlar", "price_ui": ('Цена', 'Qiymət')}
PRICE_LABEL = "Цена (за ночь или за вход, единица в price_unit)"
SEARCH_HINT = "Куда ехать задавай через city (Губа, Шеки, Габала). Без place_type покажи все виды мест."
PROMPT = """«еду в Губу, где отдохнуть» -> search_places с city=Губа без place_type: нужны и отели, и зоны отдыха, и аквапарки.
Цена необязательна: назвали цену, передай price и price_unit; «бесплатно» -> free=true без цены; не назвали, не спрашивай.
«отель», «гостиница», «хостел» -> place_type; «с завтраком» -> breakfast=true; «с детьми, семейный» -> family=true.
Ссылку (link) и «что рядом» (near) передавай, только если владелец их назвал."""
ROUTER_HINT = "куда поехать отдохнуть: отели, аквапарки, зоны отдыха, базы, достопримечательности, природа"