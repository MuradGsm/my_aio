"""Поля категории «Товары»: электроника, одежда, мебель, дом, детское, хобби, запчасти, животные и т.д.

Название товара свободный текст (name, no_filter): по нему ищут через q. Раздел (kind) выбирается из списка.
Часть полей условная (show_if). После изменений запусти update_fields.py.
"""
from ._base import apply_az, field

MAIN, SPECS, DEAL, SELLER = "Основное", "Характеристики", "Условия", "Продавец"

KINDS = [
    "Телефоны и планшеты", "Компьютеры и ноутбуки", "ТВ, аудио и фото", "Бытовая техника",
    "Одежда и обувь", "Аксессуары и украшения", "Красота и здоровье", "Мебель и интерьер",
    "Дом и сад", "Детские товары", "Спорт, хобби и книги", "Запчасти и автотовары",
    "Оборудование и инструменты", "Животные", "Другое",
]
NOT_PETS = [k for k in KINDS if k != "Животные"]
COLORS = [
    "Чёрный", "Белый", "Серый", "Серебристый", "Золотистый", "Синий", "Голубой", "Красный",
    "Зелёный", "Жёлтый", "Оранжевый", "Розовый", "Фиолетовый", "Коричневый", "Бежевый", "Разноцветный",
]

FIELDS = [
    field("kind", "Раздел", "enum", MAIN, values=KINDS, required=True),
    field("name", "Название", "str", MAIN, required=True, in_title=True, max_len=100, no_filter=True),
    field("brand", "Бренд", "str", MAIN),
    field("condition", "Состояние", "enum", MAIN, values=["Новое", "Б/у"], required=True,
          show_if={"kind": NOT_PETS}),
    field("color", "Цвет", "enum", SPECS, values=COLORS, show_if={"kind": NOT_PETS}),

    field("storage_gb", "Память, ГБ", "int", SPECS, min=1, max=8192,
          show_if={"kind": ["Телефоны и планшеты", "Компьютеры и ноутбуки"]}),
    field("ram_gb", "Оперативная память, ГБ", "int", SPECS, min=1, max=512,
          show_if={"kind": ["Телефоны и планшеты", "Компьютеры и ноутбуки"]}),
    field("size", "Размер", "str", SPECS, max_len=20, show_if={"kind": ["Одежда и обувь"]}),
    field("gender", "Для кого", "enum", SPECS, values=["Женское", "Мужское", "Унисекс", "Детское"],
          show_if={"kind": ["Одежда и обувь", "Аксессуары и украшения"]}),

    field("warranty", "Гарантия", "bool", DEAL, show_if={"kind": NOT_PETS}),
    field("delivery", "Доставка", "bool", DEAL),
    field("credit", "Рассрочка / кредит", "bool", DEAL),
    field("barter", "Обмен", "bool", DEAL),
    field("negotiable", "Торг", "bool", DEAL),
    field("urgent", "Срочно", "bool", DEAL),

    field("seller_type", "Продавец", "enum", SELLER, values=["Частное лицо", "Магазин"]),
]

AZ = {
    "kind": ("Bölmə", [
        "Telefonlar və planşetlər", "Kompüterlər və noutbuklar", "TV, audio və foto", "Məişət texnikası",
        "Geyim və ayaqqabı", "Aksesuarlar və zinət əşyaları", "Gözəllik və sağlamlıq", "Mebel və interyer",
        "Ev və bağ üçün", "Uşaq aləmi", "İdman, hobbi və kitablar", "Ehtiyat hissələri və avto məhsullar",
        "Avadanlıq və alətlər", "Heyvanlar", "Digər",
    ]),
    "name": ("Ad",),
    "brand": ("Brend",),
    "condition": ("Vəziyyəti", ["Yeni", "İşlənmiş"]),
    "color": ("Rəng", [
        "Qara", "Ağ", "Boz", "Gümüşü", "Qızılı", "Göy", "Mavi", "Qırmızı",
        "Yaşıl", "Sarı", "Narıncı", "Çəhrayı", "Bənövşəyi", "Qəhvəyi", "Bej", "Rəngarəng",
    ]),
    "storage_gb": ("Yaddaş, GB",),
    "ram_gb": ("Operativ yaddaş, GB",),
    "size": ("Ölçü",),
    "gender": ("Kimin üçün", ["Qadın", "Kişi", "Uniseks", "Uşaq"]),
    "warranty": ("Zəmanət",),
    "delivery": ("Çatdırılma",),
    "credit": ("Kredit / taksit",),
    "barter": ("Dəyişmə",),
    "negotiable": ("Razılaşma ilə",),
    "urgent": ("Təcili",),
    "seller_type": ("Satıcı", ["Fiziki şəxs", "Mağaza"]),
}
GROUP_AZ = {MAIN: "Əsas", SPECS: "Xüsusiyyətlər", DEAL: "Şərtlər", SELLER: "Satıcı"}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "goods", "title": "Товары", "fields": FIELDS, "title_az": "Məhsullar", "price_ui": ('Цена', 'Qiymət')}
PRICE_LABEL = "Цена"
SEARCH_HINT = "Название товара передавай в q (бренды и модели латиницей: iPhone 15, Samsung). Раздел kind выбирай по смыслу."
PROMPT = """Товар ищи по словам в q, а kind ставь, только если раздел очевиден. Не знаешь раздел при продаже, ставь «Другое».
«новый, yeni» -> condition=Новое; «б/у, işlənmiş» -> condition=Б/у; «с доставкой, çatdırılma» -> delivery=true; «в рассрочку, kredit, taksit» -> credit=true; «обмен, dəyişmə» -> barter=true.
У животных состояния, цвета и гарантии нет."""
ROUTER_HINT = "вещи и товары: телефоны, техника, одежда, мебель, детское, спорт, запчасти, инструменты, животные"