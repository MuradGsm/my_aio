"""Поля категории «Организации»: банки, страхование, бренды, магазины, клиники.

Карточка-справочник без цены: aio.az показывает организацию и ведёт по ссылке на её описание.
Тип цены тут только "none". После изменений запусти update_fields.py.
"""
from ._base import apply_az, field

MAIN, INFO = "Основное", "Информация"

FIELDS = [
    field("org_type", "Тип организации", "enum", MAIN, required=True,
          values=["Банк", "Страхование", "Бренд", "Магазин", "Клиника", "Образование", "Другое"]),
    field("name", "Название", "str", MAIN, required=True, in_title=True, max_len=100, no_filter=True),
    field("link", "Ссылка на описание или сайт", "url", MAIN, required=True),
    field("items", "Услуги или продукты", "list", INFO, max_len=60, max_items=12),
    field("branches", "Отделений / филиалов", "int", INFO, min=1, max=10_000),
    field("hours", "Режим работы", "str", INFO, max_len=40, no_filter=True),
    field("online", "Онлайн-обслуживание", "bool", INFO),
]

AZ = {
    "org_type": ("Təşkilatın növü", ["Bank", "Sığorta", "Brend", "Mağaza", "Klinika", "Təhsil", "Digər"]),
    "name": ("Ad",),
    "link": ("Təsvir və ya sayt keçidi",),
    "items": ("Xidmətlər və məhsullar",),
    "branches": ("Filialların sayı",),
    "hours": ("İş rejimi",),
    "online": ("Onlayn xidmət",),
}
GROUP_AZ = {MAIN: "Əsas", INFO: "Məlumat"}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "orgs", "title": "Организации", "fields": FIELDS, "price_types": ["none"], "title_az": "Təşkilatlar"}
PRICE_LABEL = "Цена (не применяется)"
SEARCH_HINT = "Название организации передавай в q. Тип организации org_type ставь по смыслу."
PROMPT = """Организации размещаются без цены: цену не спрашивай. Ссылку на описание (link) попроси, если её не дали: без неё форма не заполнится. Услуги и продукты списком в items, только если названы.
«какие банки есть» -> search_orgs с org_type=Банк."""
ROUTER_HINT = "справочник организаций: банки, страхование, бренды, магазины, клиники (со ссылкой на описание)"