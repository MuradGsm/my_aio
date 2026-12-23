from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.api.deps import DbDep
from app.categories import CATEGORIES
from app.models import Category
from app.services.listing_service import has_unit_price

router = APIRouter(prefix="/categories", tags=["categories"])


def _out(c: Category) -> dict:
    # price_types: какие типы цены допустимы (fixed, negotiable, none); берутся из кода категории
    price_types = CATEGORIES.get(c.slug, {}).get("price_types", ["fixed", "negotiable"])
    spec = CATEGORIES.get(c.slug, {})
    price_ui = spec.get("price_ui")  # подпись цены для интерфейса: ("Зарплата", "Maaş"); у разделов без цены нет
    return {
        "slug": c.slug, "title": c.title, "title_az": spec.get("title_az") or c.title,
        "fields": c.fields, "price_types": price_types,
        "location": bool(spec.get("location")),
        "complexes": bool(spec.get("complexes")),
        "exact_location": spec.get("exact_location", {}),
        "unit_price": has_unit_price(c.slug),
        "price_label": {"ru": price_ui[0], "az": price_ui[1]} if price_ui else None,
    }


@router.get("")
def list_categories(db: DbDep):
    shown = {s.strip() for s in settings.enabled_sections.split(",") if s.strip()}
    return [_out(c) for c in db.scalars(select(Category).order_by(Category.id)) if not shown or c.slug in shown]


@router.get("/{slug}")
def get_category(slug: str, db: DbDep):
    cat = db.scalar(select(Category).where(Category.slug == slug))
    if cat is None:
        raise HTTPException(404, "Категория не найдена")
    return _out(cat)