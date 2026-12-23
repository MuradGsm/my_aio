"""Поля категории «Услуги»: мастера, перевозки, репетиторы, красота, юристы и т.д.

Цена (price) значит «от»; единица в поле price_unit. Для «договорная» используется price_type=negotiable.
Название услуги свободный текст (name, no_filter): по нему ищут через q. После изменений запусти update_fields.py.
"""
from ._base import apply_az, field

MAIN, PROVIDER, TERMS = "Основное", "Исполнитель", "Условия"

TYPES = [
    "Ремонт и строительство", "Уборка и клининг", "Грузоперевозки и переезд", "Такси и водитель",
    "Эвакуатор", "Доставка и курьер", "Репетиторы и обучение", "Красота и здоровье",
    "Ремонт техники", "IT, дизайн и реклама", "Юристы и бухгалтеры", "Фото и видео",
    "Праздники и мероприятия", "Переводы", "Ветеринар и груминг", "Автоуслуги",
    "Бизнес-услуги", "Другое",
]

FIELDS = [
    field("service_type", "Вид услуги", "enum", MAIN, values=TYPES, required=True),
    field("name", "Что вы делаете", "str", MAIN, required=True, in_title=True, max_len=100, no_filter=True),
    field("price_unit", "Цена указана", "enum", MAIN,
          values=["За услугу", "За час", "За день", "За м²", "За км", "За месяц"]),

    field("items", "Прайс (услуга и цена)", "list", MAIN, max_len=60, max_items=12),

    field("provider_type", "Исполнитель", "enum", PROVIDER, values=["Частный мастер", "Компания / бригада"]),
    field("experience", "Опыт, лет", "int", PROVIDER, min=0, max=60),

    field("schedule", "Когда работаете", "enum", TERMS, values=["Круглосуточно", "Ежедневно", "По будням", "По записи"]),
    field("visit", "Выезд к клиенту", "bool", TERMS),
    field("online", "Онлайн", "bool", TERMS),
    field("warranty", "Гарантия на работу", "bool", TERMS),
    field("urgent", "Срочно", "bool", TERMS),
]

AZ = {
    "service_type": ("Xidmətin növü", [
        "Təmir və tikinti", "Təmizlik", "Yükdaşıma və köçürmə", "Taksi və sürücü",
        "Evakuator", "Çatdırılma və kuryer", "Təlim və repetitorluq", "Gözəllik və sağlamlıq",
        "Texnika təmiri", "IT, dizayn və reklam", "Hüquq və mühasibatlıq", "Foto və video",
        "Bayram və tədbirlər", "Tərcümə", "Baytarlıq və qruminq", "Avto xidmətlər",
        "Biznes xidmətləri", "Digər",
    ]),
    "name": ("Nə işlə məşğulsunuz",),
    "items": ("Qiymət siyahısı",),
    "price_unit": ("Qiymət göstərilib", ["Xidmətə görə", "Saatlıq", "Günlük", "m² üçün", "km üçün", "Aylıq"]),
    "provider_type": ("İcraçı", ["Fərdi usta", "Şirkət / briqada"]),
    "experience": ("Təcrübə, il",),
    "schedule": ("İş vaxtı", ["Gecə-gündüz", "Hər gün", "İş günləri", "Əvvəlcədən yazılma ilə"]),
    "visit": ("Ünvana gəlir",),
    "online": ("Onlayn",),
    "warranty": ("İşə zəmanət",),
    "urgent": ("Təcili",),
}
GROUP_AZ = {MAIN: "Əsas", PROVIDER: "İcraçı", TERMS: "Şərtlər"}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "services", "title": "Услуги", "fields": FIELDS, "title_az": "Xidmətlər", "price_ui": ('Цена от', 'Qiymət (başlanğıc)'),
            "location": True,  # метро, посёлок
            # точка и ориентир только у компаний: у частного мастера они раскрыли бы, где он живёт
            "exact_location": {"provider_type": ["Компания / бригада"]}}
PRICE_LABEL = "Цена от (единица в price_unit)"
# Оценка цены: «за час» и «за м²» нельзя смешивать в одной медиане.
PRICE_RULES = {"required": ["service_type", "price_unit"]}
SEARCH_HINT = "Что нужно (электрик, репетитор, грузчики) передавай в q. Вид услуги service_type ставь по смыслу."
PROMPT = """«нужен электрик, santexnik lazımdır» -> search_services с q=электрик; service_type ставь по смыслу.
Если продавец услуги не назвал цену или сказал «договорная, razılaşma ilə», передай price_type=negotiable. Единицу цены (за час, за м² и т.п.) спроси, только если цена названа и единица неясна.
«с выездом, ünvana gəlirəm» -> visit=true; «онлайн» -> online=true. Прайс по пунктам («Стрижка от 20 AZN») -> items, только если исполнитель его назвал.
«у метро Нариманов», «Elmlər m.» -> metro; «в посёлке Бина» -> settlement. Ориентир (landmark) спрашивай только у компании или бригады.
Для оценки цены обязательны service_type и price_unit: если единица неизвестна, сначала спроси (за услугу, час, день, м², км или месяц).
Профессию или работу передавай в q: внутри одного вида услуги цены сильно различаются."""
ROUTER_HINT = "услуги и мастера: ремонт, перевозки, уборка, репетиторы, красота, юристы, фото"