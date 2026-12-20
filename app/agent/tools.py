"""Tools агента. Аргументы строятся из описания категории в app/categories/."""
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from pydantic import Field, create_model

from app.categories import AGENT_HINTS, CATEGORIES
from app.core.cities import NAMES as CITY_NAMES
from app.core.db import SessionLocal
from app.schemas.listing import City, Currency, PriceType
from app.services.favorite_service import FavoriteService
from app.services.listing_service import CategoryNotFound, InvalidFilters, ListingService, is_active

CITY_HINT = (
    f"Город или район Азербайджана, по-русски ({', '.join(CITY_NAMES[:14])} и др.). "
    "Azərbaycanca названия тоже принимаются: Bakı = Баку, Gəncə = Гянджа."
)
DEFAULT_PRICE_TYPES = ["fixed", "negotiable"]


def search_tool_name(slug: str) -> str:
    return f"search_{slug}"


def sell_tool_name(slug: str) -> str:
    return f"fill_sell_{slug}"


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


def make_search_tool(spec: dict) -> StructuredTool:
    slug = spec["slug"]
    price = AGENT_HINTS[slug]["price_label"]
    args = {
        "q": _arg(str, "Слова для поиска по названию и описанию (товар, профессия, услуга). Только то, что назвал пользователь"),
        "city": _arg(City, CITY_HINT),
    }
    if "fixed" in spec.get("price_types", DEFAULT_PRICE_TYPES):
        args["price_min"] = _arg(int, f"{price}: от, в AZN")
        args["price_max"] = _arg(int, f"{price}: до, в AZN")
    sorts = ["newest"] + (["price_asc", "price_desc"] if "fixed" in spec.get("price_types", DEFAULT_PRICE_TYPES) else [])
    for f in spec["fields"]:
        if f.get("no_filter") or f["type"] in ("url", "list"):  # свободный текст: ищется через q
            continue
        key, label = f["key"], _hint(f)
        if f["type"] in ("int", "float"):
            args[f"{key}_min"] = _arg(_type(f), f"{label}: от")
            args[f"{key}_max"] = _arg(_type(f), f"{label}: до")
        else:
            args[key] = _arg(_type(f), label)
        if f.get("sortable"):
            sorts += [f"{key}_asc", f"{key}_desc"]
    if len(sorts) > 1:  # единственный вариант даёт в схеме const, и часть серверов tools его не принимает
        args["sort"] = (Literal[tuple(sorts)], Field(default="newest"))

    def search(**kwargs):
        given = {k: v for k, v in kwargs.items() if v is not None}
        common = {k: given[k] for k in ("q", "city", "price_min", "price_max", "sort") if k in given}
        filters = {k: v for k, v in given.items() if k not in common}
        with SessionLocal() as db:
            try:
                items = ListingService(db).search(category=slug, limit=50, filters=filters, **common)
            except CategoryNotFound:
                return f"Категория {slug} ещё не создана.", None
            except InvalidFilters as e:
                return f"Неверные условия поиска: {e}. Исправь и повтори.", None

        # filters уходят фронту как query-параметры /listings
        flat = {k: ",".join(v) if isinstance(v, list) else v for k, v in given.items()}
        action = {"type": "catalog", "category": slug, "filters": flat}
        if not items:
            return "Ничего не найдено. Предложи смягчить условия.", action
        note = " (показаны первые 50)" if len(items) == 50 else ""
        return f"Найдено объявлений: {len(items)}{note}.", action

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
    if len(price_types) > 1:  # единственный тип (организации, рестораны) модель не выбирает, его ставит tool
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
        given = {k: v for k, v in kwargs.items() if v is not None and v != []}
        # поля категории по порядку: условные (show_if) вне условия отбрасываем
        attrs: dict = {}
        for f in fields:
            if f["key"] in given and is_active(f, attrs):
                attrs[f["key"]] = given[f["key"]]
        data = {k: v for k, v in given.items() if k not in field_keys} | attrs
        pt = data.get("price_type")
        if pt not in price_types:
            data.pop("price_type", None)
            pt = None
        if pt in ("negotiable", "none"):
            data.pop("price", None)
        elif "fixed" not in price_types:  # раздел без цены
            data.pop("price", None)
            data["price_type"] = pt = price_types[0]
        elif "price" not in data and "none" in price_types:  # цена необязательна
            data["price_type"] = pt = "none"
        missing = [f["key"] for f in fields if f.get("required") and is_active(f, attrs) and f["key"] not in data]
        if "city" not in data:
            missing.append("city")
        if pt not in ("negotiable", "none") and "price" not in data:
            missing.append("price")
        if missing:
            return f"Не хватает: {', '.join(missing)}. Спроси только про {missing[0]}.", None
        return "Форма заполнена. Попроси продавца проверить.", {
            "type": "sell_form", "category": spec["slug"], "data": data,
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
        for tool in (make_search_tool(spec), make_sell_tool(spec, sell_tool_name(spec["slug"])))
    ),
    make_favorites_tool(),
]