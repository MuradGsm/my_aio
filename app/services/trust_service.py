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


def price_check(db, listing: Listing) -> dict:
    """Сильно ли цена недвижимости ниже похожих: та же сделка, тип, город, комнаты и район."""
    quiet = {"low": False}
    attrs = listing.attrs or {}
    deal, prop_type = attrs.get("deal"), attrs.get("prop_type")
    if not (deal and prop_type) or listing.price_type != "fixed" or listing.price is None:
        return quiet
    key = None if deal == "Посуточно" else ("sot" if prop_type == "Участок" else "area")
    size = float(attrs.get(key) or 0) if key else 1.0
    if not size:
        return quiet

    filters = [("deal", "contains", deal), ("prop_type", "contains", prop_type)]
    if rooms := attrs.get("rooms"):
        filters += [("rooms", "min", rooms), ("rooms", "max", rooms)]
    if district := attrs.get("district"):
        filters.append(("district", "contains", district))
    stats = ListingRepo(db).price_stats(category_id=listing.category_id, city=listing.city, filters=filters, per=key)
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


def _same_text(a: Listing, b: Listing) -> bool:
    """Тот же объект: совпали параметры и место, цена близка и описание почти одинаковое.
    Одних параметров мало: в новостройке много одинаковых квартир."""
    x, y = a.attrs or {}, b.attrs or {}
    keys = ("deal", "prop_type", "district", "rooms", "area", "floor", "floors_total", "sot")
    if a.city != b.city or a.metro != b.metro or any(x.get(k) != y.get(k) for k in keys):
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
    pairs = []
    for newer, older in combinations(items, 2):
        why = [name for name, same in (("photo", _same_photo), ("text", _same_text)) if same(newer, older)]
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
