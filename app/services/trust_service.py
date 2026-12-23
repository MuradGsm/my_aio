"""Доверие: предупреждение о подозрительно низкой цене и поиск дублей.

Ничего не блокируется автоматически: покупателя предупреждаем, решение о дублях принимает админ.
"""
import logging
from difflib import SequenceMatcher
from itertools import combinations

from PIL import Image
from sqlalchemy import select

from ..core import cache
from ..core.config import settings
from ..core.db import SessionLocal
from ..models import Category, Listing
from ..repositories.listing_repo import ListingRepo, price_azn

log = logging.getLogger(__name__)

LOW_PRICE_SHARE = 0.7   # ниже 70% медианы похожих
MIN_SIMILAR = 6         # вместе с самим объявлением: на малой выборке не пугаем
PHOTO_DISTANCE = 5      # из 64 бит: то же фото после сжатия или уменьшения
TEXT_SIMILARITY = 0.8
SCAN_LIMIT = 2000       # дубли ищутся среди стольких последних объявлений
CAR_YEARS = 2           # похожие машины: та же марка и модель, год ±2
# что должно совпасть, чтобы два объявления с похожим описанием считались одним и тем же
SAME_KEYS = {
    "realty": ("deal", "prop_type", "district", "rooms", "area", "floor", "floors_total", "sot"),
    "cars": ("make", "model", "year", "km"),
    "services": ("service_type", "name", "price_unit"),
}


def _realty_similar(listing: Listing) -> dict | None:
    """Та же сделка, тип, город, комнаты и район; сравнивается цена за м² (у участка за сотку)."""
    attrs = listing.attrs or {}
    deal, prop_type = attrs.get("deal"), attrs.get("prop_type")
    if not (deal and prop_type):
        return None
    key = None if deal == "Посуточно" else ("sot" if prop_type == "Участок" else "area")
    size = float(attrs.get(key) or 0) if key else 1.0
    if not size:
        return None

    filters = [("deal", "contains", deal), ("prop_type", "contains", prop_type)]
    if rooms := attrs.get("rooms"):
        filters += [("rooms", "min", rooms), ("rooms", "max", rooms)]
    if district := attrs.get("district"):
        filters.append(("district", "contains", district))
    return {"city": listing.city, "filters": filters, "per": key, "size": size}


def _car_similar(listing: Listing) -> dict | None:
    """Та же марка и модель, близкий год, по всей стране. Битую не проверяем: она дешевле по понятной причине."""
    attrs = listing.attrs or {}
    make, model, year = attrs.get("make"), attrs.get("model"), attrs.get("year")
    if not (make and model and year) or attrs.get("damaged"):
        return None
    filters = [("make", "text", make), ("model", "text", model),
               ("year", "min", year - CAR_YEARS), ("year", "max", year + CAR_YEARS)]
    return {"city": None, "filters": filters, "per": None, "size": 1.0}


SIMILAR = {"realty": _realty_similar, "cars": _car_similar}


def price_check(db, listing: Listing) -> dict:
    """Сильно ли цена ниже похожих объявлений (недвижимость и авто)."""
    quiet = {"low": False}
    if listing.price_type != "fixed" or listing.price is None:
        return quiet
    category = db.get(Category, listing.category_id)
    similar = SIMILAR.get(category.slug)
    query = similar(listing) if similar else None
    if query is None:
        return quiet
    size = query.pop("size")
    stats = ListingRepo(db).price_stats(category_id=listing.category_id, **query)
    if stats["n"] < MIN_SIMILAR:
        return quiet
    own = float(db.scalar(select(price_azn()).where(Listing.id == listing.id))) / size
    if own >= stats["p50"] * LOW_PRICE_SHARE:
        return quiet
    return {"low": True, "percent": round((1 - own / stats["p50"]) * 100), "n": stats["n"]}


def photo_hash(url: str) -> str | None:
    """dHash: 64 бита, описывающие перепады яркости. None для чужих ссылок и однотонных картинок."""
    if not url.startswith(f"{settings.media_url}/photos/"):
        return None
    try:
        with Image.open(settings.media_dir / "photos" / url.rsplit("/", 1)[-1]) as img:
            px = img.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    except Exception:
        log.warning("Не удалось прочитать фото %s", url, exc_info=True)
        return None
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = bits << 1 | (px[row * 9 + col] > px[row * 9 + col + 1])
    return f"{bits:016x}" if 0 < bits < 2**64 - 1 else None


def photo_hashes(urls: list[str]) -> list[str]:
    return [h for url in urls or [] if (h := photo_hash(url))]


def _same_photo(a: Listing, b: Listing) -> bool:
    return any(
        (int(x, 16) ^ int(y, 16)).bit_count() <= PHOTO_DISTANCE
        for x in a.photo_hashes or [] for y in b.photo_hashes or []
    )


def _same_vin(a: Listing, b: Listing) -> bool:
    x, y = ("".join(str((i.attrs or {}).get("vin") or "").split()).upper() for i in (a, b))
    return len(x) == 17 and x == y


def _value(v):
    return v.strip().lower() if isinstance(v, str) else v


def _same_text(a: Listing, b: Listing, keys: tuple) -> bool:
    """Тот же объект: совпали параметры и место, цена близка и описание почти одинаковое.
    Одних параметров мало: в новостройке много одинаковых квартир."""
    x, y = a.attrs or {}, b.attrs or {}
    if a.city != b.city or a.metro != b.metro or any(_value(x.get(k)) != _value(y.get(k)) for k in keys):
        return False
    if a.price and b.price and abs(a.price - b.price) > max(a.price, b.price) / 10:
        return False
    one, two = (" ".join(i.description.lower().split()) for i in (a, b))
    return bool(one and two) and SequenceMatcher(None, one, two).ratio() >= TEXT_SIMILARITY


def find_duplicates(db, category: str = "realty", limit: int = 100) -> list[dict]:
    items = db.scalars(
        select(Listing)
        .join(Category, Category.id == Listing.category_id)
        .where(Category.slug == category, Listing.status == "active")
        .order_by(Listing.id.desc())
        .limit(SCAN_LIMIT)
    ).all()
    keys = SAME_KEYS.get(category, SAME_KEYS["realty"])
    pairs = []
    for newer, older in combinations(items, 2):
        checks = {"photo": _same_photo(newer, older), "text": _same_text(newer, older, keys),
                  "vin": category == "cars" and _same_vin(newer, older)}
        why = [name for name, same in checks.items() if same]
        if why:
            pairs.append({"why": why, "listings": [older, newer]})
            if len(pairs) >= limit:
                break
    return pairs


def backfill() -> int:
    """Отпечатки фото для объявлений, созданных раньше: python -m app.services.trust_service"""
    with SessionLocal() as db:
        items = db.scalars(select(Listing).where(Listing.photo_hashes.is_(None))).all()
        for item in items:
            item.photo_hashes = photo_hashes(item.photos)
            item.updated_at = Listing.updated_at  # дату обновления объявления не двигаем
        db.commit()
    cache.invalidate_listings()
    return len(items)


if __name__ == "__main__":
    print(f"Готово, объявлений: {backfill()}")
