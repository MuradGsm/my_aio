"""Поля категории «Рестораны и кафе»: карточка заведения со ссылкой на меню, без цены.

Средний чек в отдельном поле avg_check. После изменений запусти update_fields.py.
"""
from ._base import apply_az, field

MAIN, INFO = "Основное", "О заведении"

FIELDS = [
    field("venue_type", "Тип заведения", "enum", MAIN, required=True,
          values=["Ресторан", "Кафе", "Кофейня", "Пиццерия", "Фастфуд", "Пекарня", "Бар", "Доставка еды"]),
    field("name", "Название", "str", MAIN, required=True, in_title=True, max_len=100, no_filter=True),
    field("link", "Ссылка на меню или сайт", "url", MAIN, required=True),
    field("cuisine", "Кухня", "multi", INFO, values=[
        "Азербайджанская", "Турецкая", "Итальянская", "Европейская", "Грузинская", "Русская",
        "Японская", "Китайская", "Индийская", "Американская", "Восточная",
    ]),
    field("avg_check", "Средний чек, AZN", "int", INFO, min=1, max=1000, sortable=True),
    field("hours", "Часы работы", "str", INFO, max_len=40, no_filter=True),
    field("address", "Адрес или район", "str", INFO, max_len=100, no_filter=True),
    field("features", "Особенности", "multi", INFO, values=[
        "Веранда", "Wi-Fi", "Доставка", "С собой", "Бронь", "Парковка", "Детское меню", "Живая музыка", "Банкеты",
    ]),
]

AZ = {
    "venue_type": ("Müəssisənin növü", ["Restoran", "Kafe", "Qəhvəxana", "Pitseriya", "Fastfud", "Çörəkxana", "Bar", "Yemək çatdırılması"]),
    "name": ("Ad",),
    "link": ("Menyu və ya sayt keçidi",),
    "cuisine": ("Mətbəx", ["Azərbaycan", "Türk", "İtalyan", "Avropa", "Gürcü", "Rus", "Yapon", "Çin", "Hind", "Amerika", "Şərq"]),
    "avg_check": ("Orta çek, AZN",),
    "hours": ("İş saatları",),
    "address": ("Ünvan və ya rayon",),
    "features": ("Xüsusiyyətlər", ["Veranda", "Wi-Fi", "Çatdırılma", "Özünlə apar", "Rezerv", "Parklama", "Uşaq menyusu", "Canlı musiqi", "Banket"]),
}
GROUP_AZ = {MAIN: "Əsas", INFO: "Müəssisə haqqında"}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "food", "title": "Рестораны и кафе", "fields": FIELDS, "price_types": ["none"], "title_az": "Restoran və kafelər"}
PRICE_LABEL = "Цена (не применяется, средний чек в avg_check)"
SEARCH_HINT = "Название или блюдо передавай в q. Тип заведения venue_type и кухню cuisine ставь по смыслу."
PROMPT = """Цену не спрашивай: у заведений есть только средний чек (avg_check, AZN). Ссылку на меню (link) попроси, если её не дали.
«азербайджанская кухня» -> cuisine=[«Азербайджанская»]; «с верандой» -> features=[«Веранда»]; «кофейня» -> venue_type=Кофейня."""
ROUTER_HINT = "рестораны, кафе, кофейни, пиццерии, доставка еды: найти где поесть или добавить заведение"