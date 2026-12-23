"""Поля категории «Авто». По ним работают валидация, фильтры поиска и tools агента.

type: str | int | float | bool | enum | multi
Фильтры выводятся из типа: int/float -> <key>_min и <key>_max, остальные -> <key>.
После изменений здесь запусти update_fields.py.

Значения в базе (attrs) всегда русские. Азербайджанские названия (label_az, values_az, group_az)
нужны только для показа и подсказок агенту.
"""


from datetime import date


def field(key, label, type_, group, **extra):
    return {"key": key, "label": label, "type": type_, "group": group, **extra}


MAIN, TECH, STATE, DEAL, EQUIP, SELLER = (
    "Основное", "Техника", "Состояние", "Сделка", "Оснащение", "Продавец",
)

FIELDS = [
    field("make", "Марка", "str", MAIN, required=True, in_title=True),
    field("model", "Модель", "str", MAIN, required=True, in_title=True),
    field("year", "Год", "int", MAIN, min=1900, max=date.today().year + 1, required=True, in_title=True, sortable=True),
    field("km", "Пробег, км", "int", MAIN, min=0, max=2_000_000, required=True, sortable=True),

    field("body", "Кузов", "enum", TECH, values=[
        "Седан", "Внедорожник", "Хэтчбек", "Универсал", "Купе", "Кабриолет",
        "Минивэн", "Фургон", "Пикап", "Автобус", "Грузовик",
    ]),
    field("fuel", "Топливо", "enum", TECH, values=[
        "Бензин", "Дизель", "Гибрид", "Plug-in гибрид", "Электро", "Газ", "Водород",
    ]),
    field("gb", "Коробка", "enum", TECH, values=["Автомат", "Механика", "Робот", "Вариатор"]),
    field("drive", "Привод", "enum", TECH, values=["Передний", "Задний", "Полный"]),
    field("engine", "Объём двигателя, л", "float", TECH, min=0, max=20),
    field("power", "Мощность, л.с.", "int", TECH, min=1, max=2500),
    field("color", "Цвет", "enum", TECH, values=[
        "Чёрный", "Белый", "Серебристый", "Серый", "Мокрый асфальт", "Синий", "Голубой",
        "Красный", "Бордовый", "Зелёный", "Хаки", "Жёлтый", "Оранжевый", "Золотистый",
        "Бежевый", "Коричневый", "Фиолетовый", "Розовый",
    ]),
    field("seats", "Количество мест", "int", TECH, min=1, max=100),
    field("market", "Для какого рынка", "enum", TECH, values=[
        "Америка", "Европа", "Китай", "Дубай", "Корея", "Япония", "Россия",
        "Официальный дилер", "Другой",
    ]),

    field("condition", "Состояние", "enum", STATE, values=["Новая", "С пробегом"]),
    field("damaged", "Битая", "bool", STATE),
    field("painted", "Крашеная", "bool", STATE),
    field("owners", "Количество владельцев", "int", STATE, min=0, max=50),
    field("vin", "VIN", "str", STATE),

    field("credit", "Кредит", "bool", DEAL),
    field("barter", "Бартер", "bool", DEAL),
    field("urgent", "Срочно", "bool", DEAL),
    field("negotiable", "Торг", "bool", DEAL),
    field("warranty", "Гарантия", "bool", DEAL),

    field("equipment", "Оснащение", "multi", EQUIP, values=[
        "Литые диски", "ABS", "Люк", "Центральный замок", "Датчик дождя", "Парктроник",
        "Кондиционер", "Подогрев сидений", "Вентиляция сидений", "Кожаный салон", "Ксенон",
        "Камера заднего вида", "Передняя камера", "Камера 360°", "Боковые шторки",
        "Проекция на стекло", "Датчик света", "Старт-стоп",
    ]),

    field("seller_type", "Продавец", "enum", SELLER, values=["Частник", "Салон"]),
    field("availability", "Наличие", "enum", SELLER, values=["В наличии", "Под заказ"]),
]

# Азербайджанский: (название поля, [значения в том же порядке, что values]).
AZ = {
    "make": ("Marka",),
    "model": ("Model",),
    "year": ("Buraxılış ili",),
    "km": ("Yürüş, km",),
    "body": ("Ban növü", [
        "Sedan", "Offroader / SUV", "Hetçbek", "Universal", "Kupe", "Kabrio",
        "Minivən", "Furqon", "Pikap", "Avtobus", "Yük maşını",
    ]),
    "fuel": ("Yanacaq növü", ["Benzin", "Dizel", "Hibrid", "Plug-in hibrid", "Elektrik", "Qaz", "Hidrogen"]),
    "gb": ("Sürətlər qutusu", ["Avtomat", "Mexaniki", "Robotlaşdırılmış", "Variator"]),
    "drive": ("Ötürücü", ["Ön", "Arxa", "Tam"]),
    "engine": ("Mühərrikin həcmi, l",),
    "power": ("Güc, a.g.",),
    "color": ("Rəng", [
        "Qara", "Ağ", "Gümüşü", "Boz", "Yaş asfalt", "Göy", "Mavi",
        "Qırmızı", "Bordo", "Yaşıl", "Xaki", "Sarı", "Narıncı", "Qızılı",
        "Bej", "Qəhvəyi", "Bənövşəyi", "Çəhrayı",
    ]),
    "seats": ("Oturacaqların sayı",),
    "market": ("Bazar", [
        "Amerika", "Avropa", "Çin", "Dubay", "Koreya", "Yaponiya", "Rusiya",
        "Rəsmi diler", "Digər",
    ]),
    "condition": ("Vəziyyəti", ["Yeni", "Sürülmüş"]),
    "damaged": ("Vuruğu var",),
    "painted": ("Rənglənib",),
    "owners": ("Sahiblərin sayı",),
    "vin": ("VIN",),
    "credit": ("Kredit",),
    "barter": ("Barter",),
    "urgent": ("Təcili",),
    "negotiable": ("Razılaşma ilə",),
    "warranty": ("Zəmanət",),
    "equipment": ("Əlavə avadanlıq", [
        "Yüngül lehimli disklər", "ABS", "Lyuk", "Mərkəzi qapanma", "Yağış sensoru", "Park radarı",
        "Kondisioner", "Oturacaqların isidilməsi", "Oturacaqların ventilyasiyası", "Dəri salon", "Ksenon lampalar",
        "Arxa görüntü kamerası", "Ön kamera", "360° kamera", "Yan pərdələr",
        "Şüşəyə proyeksiya", "İşıq sensoru", "Start-stop",
    ]),
    "seller_type": ("Satıcı", ["Fiziki şəxs", "Salon"]),
    "availability": ("Mövcudluq", ["Stokda", "Sifarişlə"]),
}
GROUP_AZ = {
    MAIN: "Əsas", TECH: "Texniki göstəricilər", STATE: "Vəziyyət",
    DEAL: "Şərtlər", EQUIP: "Avadanlıq", SELLER: "Satıcı",
}

for _f in FIELDS:
    _label, *_values = AZ[_f["key"]]
    _f["label_az"] = _label
    _f["group_az"] = GROUP_AZ[_f["group"]]
    if "values" in _f:
        assert len(_values[0]) == len(_f["values"]), _f["key"]
        _f["values_az"] = _values[0]
assert set(AZ) == {f["key"] for f in FIELDS}

CATEGORY = {"lifetime_days": 30, "slug": "cars", "title": "Авто", "fields": FIELDS, "title_az": "Avtomobillər", "price_ui": ('Цена', 'Qiymət')}
# Подсказки для агента. Не входят в CATEGORY: туда смотрят update_fields.py и API.
# Оценка цены: без марки, модели и года сравнивать нечего. Город расширяем, год не отбрасываем никогда.
PRICE_RULES = {
    "required": ["make", "model", "year"],
    "keep": ["year"],
    "tolerance": {"km": 0.30},
    "tolerance_abs": {"year": 2},  # «2018 года» сравниваем с 2016-2020
}
SEARCH_HINT = "Марку и модель пиши латиницей: BMW, Toyota."
PROMPT = """Признаки из речи переводи в поля: «в кредит» -> credit=true, «не битая» -> damaged=false, «срочно» -> urgent=true, «с люком» -> equipment=["Люк"]. Чего пользователь не говорил, не передавай.
После заполнения формы можно спросить про необязательное: коробка, топливо или описание.
Для оценки цены обязательны make, model и year: если чего-то нет, сначала спроси.
Один названный год передавай как year_min и year_max с одним значением."""
ROUTER_HINT = "легковые и грузовые автомобили, автобусы: купить, продать, найти машину"