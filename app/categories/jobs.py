"""Поля категории «Работа»: вакансии и резюме.

offer_type: Вакансия (работодатель ищет сотрудника) или Резюме (человек ищет работу).
Зарплата хранится в общей цене: price это зарплата в месяц (от), salary_to это «до».
«Договорная» это price_type=negotiable. Должность свободный текст (position, no_filter): ищется через q.
Часть полей относится только к вакансии, часть только к резюме (show_if). После изменений запусти update_fields.py.
"""
from ._base import apply_az, field

MAIN, TERMS, CANDIDATE, EMPLOYER = "Основное", "Условия", "Требования", "Работодатель"

CATEGORIES_JOB = [
    "Продажи и торговля", "Рестораны и туризм", "Строительство и ремонт", "Бухгалтерия и финансы",
    "IT и интернет", "Маркетинг, реклама и дизайн", "Образование", "Медицина и фармацевтика",
    "Транспорт и логистика", "Производство и промышленность", "Безопасность и охрана",
    "Администрация и секретариат", "Красота и фитнес", "Клининг и домашний персонал",
    "Юриспруденция", "Менеджмент и HR", "Колл-центр и поддержка", "Банки и страхование",
    "Сельское хозяйство", "Другое",
]
VACANCY, RESUME = ["Вакансия"], ["Резюме"]

FIELDS = [
    field("offer_type", "Тип объявления", "enum", MAIN, values=["Вакансия", "Резюме"], required=True,
          default_search="Вакансия"),  # вакансии и резюме никогда не показываются вместе
    field("position", "Должность", "str", MAIN, required=True, in_title=True, max_len=100, no_filter=True),
    field("job_category", "Сфера", "enum", MAIN, values=CATEGORIES_JOB, required=True),
    field("employment", "Занятость", "enum", MAIN, required=True,
          values=["Полный день", "Неполный день", "Сменный график", "Удалённо", "Стажировка", "Разовая работа"]),

    field("salary_to", "Зарплата до, AZN", "int", TERMS, min=0, max=1_000_000, sortable=True, gte_price=True,
          no_filter=True),  # учитывается общим фильтром зарплаты (диапазон от-до)
    field("schedule", "График", "enum", TERMS, values=["5/2", "6/1", "2/2", "Сменный", "Свободный"]),
    field("benefits", "Условия работы", "multi", TERMS, show_if={"offer_type": VACANCY}, values=[
        "Официальное оформление", "Питание", "Транспорт", "Форма", "Бонусы", "Страховка", "Обучение", "Жильё",
    ]),

    field("experience", "Опыт", "enum", CANDIDATE,
          values=["Без опыта", "До 1 года", "1–3 года", "3–5 лет", "Более 5 лет"],
          # вакансия без опыта подходит соискателю с любым опытом; на резюме это не распространяется
          also_match=("Без опыта", {"offer_type": "Вакансия"})),
    field("education", "Образование", "enum", CANDIDATE,
          values=["Не важно", "Среднее", "Среднее специальное", "Неполное высшее", "Высшее", "Магистр"]),
    field("age", "Возраст (по желанию)", "int", CANDIDATE, min=15, max=80, show_if={"offer_type": RESUME}),
    field("languages", "Языки", "multi", CANDIDATE,
          values=["Азербайджанский", "Русский", "Английский", "Турецкий", "Другой"]),

    field("link", "Ссылка на вакансию или описание", "url", EMPLOYER, show_if={"offer_type": VACANCY}),
    field("employer_type", "Работодатель", "enum", EMPLOYER, show_if={"offer_type": VACANCY},
          values=["Компания", "Частное лицо", "Кадровое агентство"]),
    field("company", "Название компании", "str", EMPLOYER, max_len=80, show_if={"offer_type": VACANCY}),
    field("urgent", "Срочно", "bool", EMPLOYER),
]

AZ = {
    "offer_type": ("Elanın növü", ["Vakansiya", "Rezyume"]),
    "position": ("Vəzifə",),
    "job_category": ("Sahə", [
        "Satış və ticarət", "Restoran və turizm", "Tikinti və təmir", "Mühasibat və maliyyə",
        "İT və internet", "Marketinq, reklam və dizayn", "Təhsil", "Tibb və əczaçılıq",
        "Nəqliyyat və logistika", "İstehsalat və sənaye", "Təhlükəsizlik və mühafizə",
        "İnzibati və katiblik", "Gözəllik və fitnes", "Təmizlik və ev işçiləri",
        "Hüquq", "Menecment və HR", "Çağrı mərkəzi və dəstək", "Bank və sığorta",
        "Kənd təsərrüfatı", "Digər",
    ]),
    "employment": ("İş rejimi", ["Tam ştat", "Yarım ştat", "Növbəli", "Distant", "Təcrübə", "Birdəfəlik iş"]),
    "salary_to": ("Maaş (maksimum), AZN",),
    "schedule": ("İş qrafiki", ["5/2", "6/1", "2/2", "Növbəli", "Sərbəst"]),
    "benefits": ("İş şəraiti", [
        "Rəsmi qeydiyyat", "Yemək", "Nəqliyyat", "Forma", "Bonus", "Sığorta", "Təlim", "Yaşayış yeri",
    ]),
    "experience": ("Təcrübə", ["Təcrübəsiz", "1 ilə qədər", "1–3 il", "3–5 il", "5 ildən çox"]),
    "education": ("Təhsil", ["Fərq etmir", "Orta", "Orta ixtisas", "Natamam ali", "Ali", "Magistr"]),
    "age": ("Yaş (istəyə görə)",),
    "languages": ("Dillər", ["Azərbaycan", "Rus", "İngilis", "Türk", "Digər"]),
    "link": ("Vakansiya keçidi",),
    "employer_type": ("İşəgötürən", ["Şirkət", "Fiziki şəxs", "Kadr agentliyi"]),
    "company": ("Şirkətin adı",),
    "urgent": ("Təcili",),
}
GROUP_AZ = {MAIN: "Əsas", TERMS: "Şərtlər", CANDIDATE: "Tələblər", EMPLOYER: "İşəgötürən"}
apply_az(FIELDS, AZ, GROUP_AZ)

CATEGORY = {"slug": "jobs", "title": "Работа", "fields": FIELDS, "title_az": "İş", "price_ui": ('Зарплата', 'Maaş'),
            "retired": ("gender", "age_from", "age_to"),
            "location": True,
            "lifetime_days": 30,  # потом объявление уходит из поиска, пока владелец не продлит
            "wishes": ["студентам", "гибкий график", "ежедневная оплата"],
            # точка и ориентир только у вакансии: в резюме они раскрыли бы, где живёт человек
            "exact_location": {"offer_type": VACANCY}}  # убранные поля: в базе остаются, наружу не отдаются
PRICE_LABEL = "Зарплата в месяц, от"
SEARCH_HINT = "Профессию передавай в q (бухгалтер, официант). Зарплата это price_min/price_max, она в AZN за месяц."
PROMPT = """«ищу работу, iş axtarıram» -> это ПОИСК вакансий: search_jobs с offer_type=Вакансия. «ищу сотрудника, işçi axtarıram» -> search_jobs с offer_type=Резюме.
Форму fill_sell_jobs вызывай, только если просят разместить: «разместить вакансию, нужен работник» -> offer_type=Вакансия; «создать резюме, разместить резюме» -> offer_type=Резюме.
Зарплата: price это минимум в месяц, максимум в salary_to. «договорная, razılaşma ilə» -> price_type=negotiable без цены. Ссылку на вакансию (link) спрашивай, только если работодатель сам про неё сказал: площадка лишь связывает с работодателем.
Требования к полу и возрасту в вакансиях запрещены (статья 16 Трудового кодекса): не спрашивай их и не пиши в description, коротко объясни почему.
«полный день, tam ştat» -> employment=Полный день; «удалённо, distant» -> employment=Удалённо; «без опыта» -> experience=Без опыта; «подработка студенту, tələbə üçün» -> wishes=[«студентам»], а НЕ q; на вопрос о средней зарплате вызывай price_jobs с профессией в q; «оформление по ТК, rəsmi» -> benefits=[«Официальное оформление»]."""
ROUTER_HINT = "вакансии и резюме: поиск работы и поиск сотрудников"