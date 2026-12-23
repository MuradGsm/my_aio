"""Tools агента. Аргументы строятся из описания категории в app/categories/."""
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from pydantic import Field, create_model

from app.categories import AGENT_HINTS, CATEGORIES
from app.core.cities import NAMES as CITY_NAMES
from app.core.locations import BAKU, METRO_NAMES, SETTLEMENT_NAMES
from app.core.db import SessionLocal
from app.core.wishes import WISHES
from app.schemas.listing import City, Currency
from app.services.favorite_service import FavoriteService
from app.services.listing_service import CategoryNotFound, InvalidFilters, ListingService, is_active
from app.services.price_service import PriceService
from app.services.suggest_service import suggest

CITY_HINT = (
    f"Город или район Азербайджана, по-русски ({', '.join(CITY_NAMES[:14])} и др.). "
    "Azərbaycanca названия тоже принимаются: Bakı = Баку, Gəncə = Гянджа."
)
DEFAULT_PRICE_TYPES = ["fixed", "negotiable"]
COMMON_SEARCH_KEYS = ("q", "city", "price_min", "price_max", "sort")


def search_tool_name(slug: str) -> str:
    return f"search_{slug}"


def sell_tool_name(slug: str) -> str:
    return f"fill_sell_{slug}"


def price_tool_name(slug: str) -> str:
    return f"price_{slug}"


def has_price(spec: dict) -> bool:
    return "fixed" in spec.get("price_types", DEFAULT_PRICE_TYPES)


def _type(f: dict):
    kind = f["type"]
    if kind in ("enum", "multi"):
        choice = Literal[tuple(f["values"])]
        return list[choice] if kind == "multi" else choice
    return {"str": str, "int": int, "float": float, "bool": bool, "url": str, "list": list[str]}[kind]


def _hint(f: dict) -> str:
    """Подпись поля для LLM: русское и азербайджанское названия, у списков соответствие значений."""
    text = f["label"]
    if f.get("label_az"):
        text += f" / {f['label_az']}"
    if f.get("values_az"):
        pairs = [f"{az} = {ru}" for az, ru in zip(f["values_az"], f["values"]) if az != ru]
        if pairs:
            text += ". Azərbaycanca: " + "; ".join(pairs)
    if f.get("show_if"):
        cond = "; ".join(f"{k} = {' / '.join(map(str, vals))}" for k, vals in f["show_if"].items())
        text += f". Относится к: {cond}"
    return text


def _arg(tp, description: str | None = None):
    return (tp | None, Field(default=None, description=description))


def _location_args() -> dict:
    return {
        "metro": _arg(Literal[tuple(METRO_NAMES)], "Станция метро Баку. Elmlər m. = Элмляр Академиясы"),
        "settlement": _arg(Literal[tuple(SETTLEMENT_NAMES)], "Посёлок (qəsəbə) в Баку, не станция метро"),
    }


def _normalize_search_values(given: dict) -> dict:
    cleaned: dict = {}
    for k, v in given.items():
        if v is None:
            continue
        if isinstance(v, str):
            v = v.strip()
            if not v:
                continue
        elif isinstance(v, list):
            v = [item.strip() if isinstance(item, str) else item for item in v if item is not None and item != ""]
            if not v:
                continue
        cleaned[k] = v
    return cleaned


def _collect_active_attrs(fields: list[dict], given: dict) -> dict:
    """Собирает атрибуты строго в порядке spec['fields'], чтобы show_if работал предсказуемо."""
    attrs: dict = {}
    for _ in range(2):
        changed = False
        for f in fields:
            key = f["key"]
            if key in attrs or key not in given:
                continue
            if is_active(f, attrs):
                attrs[key] = given[key]
                changed = True
        if not changed:
            break
    return attrs


def _normalize_pricing(data: dict, price_types: list[str]) -> str | None:
    pt = data.get("price_type")
    if pt not in price_types:
        data.pop("price_type", None)
        pt = None

    if "fixed" not in price_types:
        data.pop("price", None)
        data.pop("currency", None)
        pt = price_types[0]
        data["price_type"] = pt
        return pt

    if pt in ("negotiable", "none"):
        data.pop("price", None)
        return pt

    if "price" not in data and "none" in price_types:
        pt = "none"
        data["price_type"] = pt
        return pt

    if "price" in data and pt is None:
        pt = "fixed"
        data["price_type"] = pt
    return pt


def _filter_args(spec: dict, with_price: bool = True, with_sort: bool = True) -> dict:
    """Аргументы-условия из описания категории. Общие для поиска и оценки цены."""
    price = AGENT_HINTS[spec["slug"]]["price_label"]
    can_price = has_price(spec)
    args = {
        "q": _arg(str, "Слова для поиска по названию и описанию (товар, профессия, услуга). Только то, что назвал пользователь"),
        "city": _arg(City, CITY_HINT),
    }
    if spec.get("location"):
        args |= _location_args()
    if spec.get("complexes"):
        args["complex"] = _arg(str, "Название жилого комплекса (yaşayış kompleksi), только если пользователь его назвал")
    if with_price and can_price:
        args["price_min"] = _arg(int, f"{price}: от, в AZN")
        args["price_max"] = _arg(int, f"{price}: до, в AZN")
    sorts = ["newest"] + (["price_asc", "price_desc"] if can_price else [])
    if AGENT_HINTS[spec["slug"]]["price_rules"].get("per_unit_default"):
        sorts += ["unit_price_asc", "unit_price_desc"]  # дешевле/дороже за м²
    for f in spec["fields"]:
        if f.get("no_filter") or f["type"] in ("url", "list"):
            continue
        key, label = f["key"], _hint(f)
        if f["type"] in ("int", "float"):
            args[f"{key}_min"] = _arg(_type(f), f"{label}: от")
            args[f"{key}_max"] = _arg(_type(f), f"{label}: до")
        else:
            args[key] = _arg(_type(f), label)
        if f.get("sortable"):
            sorts += [f"{key}_asc", f"{key}_desc"]
    if with_sort and len(sorts) > 1:
        args["sort"] = (Literal[tuple(sorts)], Field(default="newest"))
    return args


def _apply_defaults(spec: dict, given: dict) -> None:
    """default_search: без этого поиск и оценка смешали бы вакансии с резюме."""
    for f in spec["fields"]:
        if "default_search" in f:
            given.setdefault(f["key"], f["default_search"])


def make_search_tool(spec: dict) -> StructuredTool:
    slug = spec["slug"]
    args = _filter_args(spec)
    if spec.get("wishes"):
        args["wishes"] = _arg(list[Literal[tuple(spec["wishes"])]], "Пожелания покупателя: " + "; ".join(
            f"{WISHES[ru][0]} = {ru}" for ru in spec["wishes"]))

    def search(**kwargs):
        given = _normalize_search_values(kwargs)
        _apply_defaults(spec, given)
        wishes = given.pop("wishes", None)
        common = {k: given[k] for k in COMMON_SEARCH_KEYS if k in given}
        filters = {k: v for k, v in given.items() if k not in common}
        suggestions, mentioned = [], None
        with SessionLocal() as db:
            try:
                service = ListingService(db)
                n = service.count(category=slug, filters=filters, **common)
                if not n:
                    suggestions = suggest(service, slug, {k: v for k, v in common.items() if k != "sort"}, filters)
                elif wishes:
                    mentioned = service.count_mentions(wishes, category=slug, filters=filters, **common)
            except CategoryNotFound:
                return f"Категория {slug} ещё не создана.", None
            except InvalidFilters as e:
                return f"Неверные условия поиска: {e}. Исправь и повтори.", None

        flat = {k: ",".join(str(x) for x in v) if isinstance(v, list) else v for k, v in given.items()}
        if wishes:
            flat["wishes"] = ",".join(wishes)
        action = {"type": "catalog", "category": slug, "filters": flat}
        if not n:
            if not suggestions:
                return "Ничего не найдено. Предложи смягчить условия.", action
            if wishes:
                for s in suggestions:
                    s["filters"] = s["filters"] | {"wishes": ",".join(wishes)}
            action["suggestions"] = suggestions
            options = "; ".join(f"{s['label']}: {s['n']}" for s in suggestions)
            return f"Ничего не найдено. Есть варианты (объявлений): {options}. Предложи один из них.", action
        text = f"Найдено объявлений: {n}."
        if wishes:
            text += (f" Пожелания ({', '.join(wishes)}) не фильтр: упомянуты в тексте {mentioned} объявлений, "
                     "они показаны первыми. Про остальные это неизвестно.")
        return text, action

    return StructuredTool.from_function(
        func=search,
        name=search_tool_name(slug),
        description=(
            f"Ищет активные объявления, категория «{spec['title']}». Передавай ВСЕ условия из диалога заново, "
            f"и только те, что назвал пользователь. Цена в AZN. {AGENT_HINTS[slug]['search_hint']}"
        ),
        args_schema=create_model(f"Search_{slug}", **args),
        response_format="content_and_artifact",
    )


def make_sell_tool(spec: dict, name: str) -> StructuredTool:
    price_types = spec.get("price_types", DEFAULT_PRICE_TYPES)
    args = {}
    if "fixed" in price_types:
        args["price"] = _arg(int, f"{AGENT_HINTS[spec['slug']]['price_label']}: числом, без конвертации")
    extra = [t for t in price_types if t != "fixed"]
    if len(price_types) > 1:
        notes = {
            "negotiable": "negotiable только если продавец сказал «договорная» / «razılaşma ilə» и цену не назвал",
            "none": "none: цена не указывается (бесплатно или не названа)",
        }
        args["price_type"] = _arg(Literal[tuple(price_types)], "; ".join(notes[t] for t in extra) + "; иначе не передавай")
    args |= {
        "currency": _arg(Currency, "Валюта цены. Манат = AZN, по умолчанию AZN"),
        "city": _arg(City, CITY_HINT),
        "description": _arg(str),
    }
    if spec.get("location"):
        args |= _location_args() | {"landmark": _arg(str, "Ориентир: только если продавец назвал")}
    for f in spec["fields"]:
        args[f["key"]] = _arg(_type(f), _hint(f))
    fields = spec["fields"]
    field_keys = {f["key"] for f in fields}

    def fill(config: RunnableConfig, **kwargs):
        if not config.get("configurable", {}).get("authed"):
            return (
                "Пользователь не вошёл в аккаунт. Попроси его войти по кнопке в чате и пока ничего не спрашивай.",
                {"type": "login"},
            )
        given = _normalize_search_values(kwargs)
        attrs = _collect_active_attrs(fields, given)
        data = {k: v for k, v in given.items() if k not in field_keys} | attrs
        pt = _normalize_pricing(data, price_types)
        if data.get("metro") or data.get("settlement"):
            data.setdefault("city", BAKU)  # метро и посёлки есть только в Баку
            if data["city"] != BAKU:
                data.pop("metro", None)
                data.pop("settlement", None)

        missing = [f["key"] for f in fields if f.get("required") and is_active(f, attrs) and f["key"] not in data]
        if "city" not in data:
            missing.append("city")
        if pt not in ("negotiable", "none") and "price" not in data:
            missing.append("price")

        if missing:
            filled = sorted(k for k in data if k not in missing)
            summary = f"Уже заполнено: {', '.join(filled)}. " if filled else ""
            return f"{summary}Не хватает: {', '.join(missing)}. Спроси только про {missing[0]}.", None
        return "Форма заполнена. Попроси продавца проверить.", {
            "type": "sell_form",
            "category": spec["slug"],
            "data": data,
        }

    return StructuredTool.from_function(
        func=fill,
        name=name,
        description=(
            f"Заполняет форму продажи, категория «{spec['title']}». Передавай все известные из диалога данные. "
            "Необязательные поля только если продавец их назвал. Ничего не выдумывай. Объявление не публикует."
        ),
        args_schema=create_model(f"Sell_{spec['slug']}", **args),
        response_format="content_and_artifact",
    )


def make_price_tool(spec: dict) -> StructuredTool:
    slug = spec["slug"]
    args = _filter_args(spec, with_price=False, with_sort=False)
    args["my_price"] = _arg(int, "Цена самого пользователя в AZN: только если он её назвал (например, «дорого ли за 30000»)")

    def estimate(**kwargs):
        given = _normalize_search_values(kwargs)
        my_price = given.pop("my_price", None)
        _apply_defaults(spec, given)
        common = {k: given[k] for k in ("q", "city") if k in given}
        filters = {k: v for k, v in given.items() if k not in common}
        with SessionLocal() as db:
            try:
                est = PriceService(db).estimate(category=slug, filters=filters, my_price=my_price, **common)
            except CategoryNotFound:
                return f"Категория {slug} ещё не создана.", None
            except InvalidFilters as e:
                return f"Неверные условия: {e}. Исправь и повтори.", None
        return est.to_text(), est.to_artifact()

    return StructuredTool.from_function(
        func=estimate,
        name=price_tool_name(slug),
        description=(
            f"Оценивает рыночную цену по активным объявлениям, категория «{spec['title']}»: медиана и типичный диапазон. "
            "Используй на вопросы «сколько стоит», «дорого ли», «какую цену поставить». Условия передавай как при поиске, "
            "только те, что назвал пользователь. Если он назвал свою цену, передай её в my_price. "
            "В ответе называй только числа из результата инструмента."
        ),
        args_schema=create_model(f"Price_{slug}", **args),
        response_format="content_and_artifact",
    )


def make_favorites_tool() -> StructuredTool:
    def show(config: RunnableConfig):
        conf = config.get("configurable", {})
        if not conf.get("authed"):
            return (
                "Пользователь не вошёл в аккаунт. Попроси его войти по кнопке в чате: избранное доступно после входа.",
                {"type": "login"},
            )
        with SessionLocal() as db:
            count = FavoriteService(db).count(conf["user_id"])
        if not count:
            return "В избранном пока пусто. Предложи найти объявление и нажать на сердечко.", {"type": "favorites"}
        return f"Избранное открыто на панели справа, объявлений: {count}.", {"type": "favorites"}

    return StructuredTool.from_function(
        func=show,
        name="show_favorites",
        description="Открывает избранные объявления пользователя. Используй, когда просят показать избранное.",
        args_schema=create_model("ShowFavorites"),
        response_format="content_and_artifact",
    )


TOOLS = [
    *(
        tool
        for spec in CATEGORIES.values()
        for tool in (
            make_search_tool(spec),
            make_sell_tool(spec, sell_tool_name(spec["slug"])),
            *([make_price_tool(spec)] if has_price(spec) else []),
        )
    ),
    make_favorites_tool(),
]