from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from app.core.db import SessionLocal
from app.schemas.listing import City
from app.services.listing_service import CategoryNotFound, ListingService

Gearbox = Literal["Автомат", "Механика"]
Fuel = Literal["Бензин", "Дизель", "Гибрид"]
Body = Literal["Седан", "Внедорожник", "Хэтчбек"]
Sort = Literal["newest", "price_asc", "price_desc", "year_desc", "km_asc"]


@tool(response_format="content_and_artifact")
def search_cars(
    make: str | None = None,
    model: str | None = None,
    city: City | None = None,
    gb: Gearbox | None = None,
    fuel: Fuel | None = None,
    body: Body | None = None,
    price_min: int | None = None,
    price_max: int | None = None,
    year_min: int | None = None,
    year_max: int | None = None,
    km_max: int | None = None,
    sort: Sort = "newest",
):
    """Ищет активные объявления авто. Передавай ВСЕ условия из диалога заново.
    Цена в AZN, пробег в км. Марку и модель пиши латиницей: BMW, Toyota."""
    params = {
        "make": make, "model": model, "city": city,
        "gb": gb, "fuel": fuel, "body": body,
        "price_min": price_min, "price_max": price_max,
        "year_min": year_min, "year_max": year_max,
        "km_max": km_max, "sort": sort,
    }
    filters = {k: v for k, v in params.items() if v is not None}

    with SessionLocal() as db:
        try:
            items = ListingService(db).search(category="cars", limit=50, **filters)
        except CategoryNotFound:
            return "Категория cars ещё не создана.", None

    action = {"type": "catalog", "filters": filters}
    if not items:
        return "Ничего не найдено. Предложи смягчить условия.", action
    note = " (показаны первые 50)" if len(items) == 50 else ""
    return f"Найдено объявлений: {len(items)}{note}.", action


@tool(response_format="content_and_artifact")
def fill_sell_form(
    config: RunnableConfig,
    make: str | None = None,
    model: str | None = None,
    year: int | None = None,
    km: int | None = None,
    price: int | None = None,
    city: City | None = None,
    gb: Gearbox | None = None,
    fuel: Fuel | None = None,
    body: Body | None = None,
    description: str | None = None,
):
    """Заполняет форму продажи авто. Передавай все известные из диалога данные.
    Ничего не выдумывай. Объявление не публикует."""
    if not config.get("configurable", {}).get("authed"):
        return (
            "Пользователь не вошёл в аккаунт. Попроси его войти по кнопке в чате и пока ничего не спрашивай.",
            {"type": "login"},
        )
    values = {
        "make": make, "model": model, "year": year, "km": km,
        "price": price, "city": city, "gb": gb, "fuel": fuel,
        "body": body, "description": description,
    }
    data = {k: v for k, v in values.items() if v is not None}
    required = ["make", "model", "year", "km", "price", "city"]
    missing = [k for k in required if k not in data]
    if missing:
        return f"Не хватает: {', '.join(missing)}. Спроси только про {missing[0]}.", None
    return "Форма заполнена. Попроси продавца проверить.", {"type": "sell_form", "data": data}


TOOLS = [search_cars, fill_sell_form]