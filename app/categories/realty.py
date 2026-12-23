"""Поля категории «Недвижимость»: квартиры, дома и дачи, участки, коммерческая, гаражи.

Продажа, аренда и посуточная аренда в одной категории (поле deal). Цена (price) значит:
при продаже цена объекта, при аренде за месяц, при посуточной за сутки.
Часть полей условная (show_if): комнаты и этаж только для квартиры, сотки только для дома и участка.
После изменений здесь запусти update_fields.py. Значения в базе русские, az только для показа и подсказок агенту.
"""
from ._base import apply_az, field

MAIN, PARAMS, LAND, STATE, DEAL, SELLER = (
    "Основное", "Параметры", "Участок и коммуникации", "Состояние", "Условия", "Продавец",
)

TYPES = ["Квартира", "Дом / дача", "Участок", "Коммерческая", "Гараж"]
HOME = ["Квартира", "Дом / дача"]
BUILT = ["Квартира", "Дом / дача", "Коммерческая"]
SALE = ["Продажа"]

DISTRICTS = [
    "Бинагадинский", "Хазарский", "Гарадагский", "Наримановский", "Насиминский", "Низаминский",
    "Пираллахинский", "Сабунчинский", "Сабаильский", "Сураханский", "Хатаинский", "Ясамальский", "Другой",
]

FIELDS = [
    field("prop_type", "Тип недвижимости", "enum", MAIN, values=TYPES, required=True, in_title=True),
    field("deal", "Вид сделки", "enum", MAIN, values=["Продажа", "Аренда", "Посуточно"], required=True),
    field("district", "Район Баку", "enum", MAIN, values=DISTRICTS),

    field("rooms", "Комнат", "int", PARAMS, min=1, max=50, required=True, in_title=True,
          title_fmt="{}-комн.", show_if={"prop_type": HOME}),
    field("area", "Площадь, м²", "float", PARAMS, min=1, max=100_000, required=True, in_title=True,
          title_fmt="{} м²", sortable=True,
          show_if={"prop_type": ["Квартира", "Дом / дача", "Коммерческая", "Гараж"]}),
    field("floor", "Этаж", "int", PARAMS, min=0, max=100, lte="floors_total",
          show_if={"prop_type": ["Квартира", "Коммерческая"]}),
    field("floors_total", "Этажей в здании", "int", PARAMS, min=1, max=100, show_if={"prop_type": BUILT}),
    field("building", "Тип дома", "enum", PARAMS, values=["Новостройка", "Вторичка"],
          show_if={"prop_type": ["Квартира"]}),
    field("baths", "Санузлов", "int", PARAMS, min=0, max=10, show_if={"prop_type": HOME}),
    field("commercial_type", "Вид объекта", "enum", PARAMS,
          values=["Офис", "Магазин", "Склад", "Общепит", "Производство", "Другое"],
          show_if={"prop_type": ["Коммерческая"]}),

    field("sot", "Площадь участка, сот.", "float", LAND, min=0.1, max=100_000, required=True, in_title=True,
          title_fmt="{} сот.", sortable=True, show_if={"prop_type": ["Дом / дача", "Участок"]}),
    field("land_purpose", "Назначение участка", "enum", LAND,
          values=["Строительство", "Сельское хозяйство", "Бизнес", "Промышленность"],
          show_if={"prop_type": ["Участок"]}),
    field("utilities", "Коммуникации", "multi", LAND, values=["Газ", "Свет", "Вода", "Канализация"],
          show_if={"prop_type": ["Дом / дача", "Участок"]}),

    field("repair", "Ремонт", "enum", STATE, values=["Без ремонта", "Средний", "Хороший", "Отличный"],
          show_if={"prop_type": BUILT}),
    field("furnished", "С мебелью", "bool", STATE, show_if={"prop_type": BUILT}),

    field("documents", "Документ", "enum", DEAL, values=["Купчая (выписка)", "Договор", "Другой"],
          show_if={"deal": SALE}),
    field("mortgage", "Подходит под ипотеку", "bool", DEAL, show_if={"deal": SALE, "prop_type": HOME}),
    field("barter", "Бартер", "bool", DEAL, show_if={"deal": SALE}),
    field("negotiable", "Торг", "bool", DEAL),
    field("urgent", "Срочно", "bool", DEAL),

    field("seller_type", "Продавец", "enum", SELLER, values=["Собственник", "Маклер", "Агентство", "Застройщик"]),  # со слов продавца
]

AZ = {
    "prop_type": ("Əmlakın növü", ["Mənzil", "Ev / bağ evi", "Torpaq", "Obyekt", "Qaraj"]),
    "deal": ("Əməliyyat növü", ["Satış", "İcarə", "Günlük kirayə"]),
    "district": ("Rayon (Bakı)", [
        "Binəqədi", "Xəzər", "Qaradağ", "Nərimanov", "Nəsimi", "Nizami",
        "Pirallahı", "Sabunçu", "Səbail", "Suraxanı", "Xətai", "Yasamal", "Digər",
    ]),
    "rooms": ("Otaq sayı",),
    "area": ("Sahə, m²",),
    "floor": ("Mərtəbə",),
    "floors_total": ("Binanın mərtəbə sayı",),
    "building": ("Tikili növü", ["Yeni tikili", "Köhnə tikili"]),
    "baths": ("Sanitar qovşaq sayı",),
    "commercial_type": ("Obyektin növü", ["Ofis", "Mağaza", "Anbar", "İctimai iaşə", "İstehsalat", "Digər"]),
    "sot": ("Torpaq sahəsi, sot",),
    "land_purpose": ("Torpağın təyinatı", ["Tikinti", "Kənd təsərrüfatı", "Biznes", "Sənaye"]),
    "utilities": ("Kommunikasiyalar", ["Qaz", "İşıq", "Su", "Kanalizasiya"]),
    "repair": ("Təmir", ["Təmirsiz", "Orta", "Yaxşı", "Əla"]),
    "furnished": ("Mebelli",),
    "documents": ("Sənəd", ["Çıxarış (kupça)", "Müqavilə", "Digər"]),
    "mortgage": ("İpoteka",),
    "barter": ("Barter",),
    "negotiable": ("Razılaşma ilə",),
    "urgent": ("Təcili",),
    "seller_type": ("Elan sahibi", ["Sahibindən", "Vasitəçi", "Agentlik", "Tikinti şirkəti"]),
}
GROUP_AZ = {
    MAIN: "Əsas", PARAMS: "Xüsusiyyətlər", LAND: "Torpaq və kommunikasiyalar",
    STATE: "Vəziyyət", DEAL: "Şərtlər", SELLER: "Satıcı",
}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "realty", "title": "Недвижимость", "fields": FIELDS, "title_az": "Daşınmaz əmlak", "price_ui": ('Цена', 'Qiymət'),
            "lifetime_days": 30,
            "location": True,  # метро, посёлок, ориентир
            "complexes": True,  # жилой комплекс
            "wishes": ["тихо", "для семьи", "школа", "детский сад", "парк", "море", "парковка"]}  # пожелания покупателя
# Подсказки для агента. Не входят в CATEGORY: туда смотрят update_fields.py и API.
PRICE_LABEL = "Цена (при аренде за месяц, при посуточной аренде за сутки)"
SEARCH_HINT = "Название района Баку бери из схемы. Метраж квартиры это area, сотки участка это sot."
PROMPT = """«купить, satılır, satın alıram» -> deal=Продажа; «снять, сдать, kirayə, icarə» -> deal=Аренда; «посуточно, günlük» -> deal=Посуточно.
«3-комнатная, 3 otaqlı» -> rooms=3 (в поиске rooms_min=3 и rooms_max=3). «новостройка, yeni tikili» -> building=Новостройка. «kupçalı, с купчей» -> documents=Купчая (выписка). «ипотека, ipoteka» -> mortgage=true. «собственник, sahibindən» -> seller_type=Собственник.
Если продавец не назвал вид сделки, спроси один раз: продажа, аренда или посуточно.
У участка площадь в сотках (sot), метры не спрашивай. Этаж не может быть больше числа этажей в здании.
«Elmlər m.», «м. Гянджлик», «у метро Нариманов» -> metro. «Bakıxanov qəs.», «в посёлке Бина» -> settlement. Ориентир («рядом с парком») -> landmark при продаже.
При поиске «тихо», «для семьи», «рядом школа» -> wishes, а НЕ q. Это не фильтр: не обещай, что все объявления такие.
Для оценки цены обязательны deal и prop_type: если они неизвестны, сначала спроси."""
# Оценка цены: без этих полей сравнивать нечего; выборку не расширяем (ни комнаты, ни город не отбрасываем).
PRICE_RULES = {
    "required": ["deal", "prop_type"],
    "strict": True,
    "per_unit": {"Участок": ("sot", "сот.")},  # для остальных типов: площадь, м²
    "per_unit_default": ("area", "м²"),
    "tolerance": {"area": 0.15, "sot": 0.20},  # «65 м²» сравниваем с 55-75, точных совпадений почти не бывает
}
ROUTER_HINT = "квартиры, дома, дачи, участки, коммерческая недвижимость, гаражи: купить, продать, снять, сдать"