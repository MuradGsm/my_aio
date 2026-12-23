"""Приводит марки в уже созданных объявлениях к одному написанию. Запускать один раз: python -m scripts.normalize_makes"""
from sqlalchemy import select

from app.core import cache
from app.core.db import SessionLocal
from app.core.makes import normalize_make
from app.models import Category, Listing


def main() -> None:
    changed = 0
    with SessionLocal() as db:
        items = db.scalars(select(Listing).join(Category, Category.id == Listing.category_id).where(Category.slug == "cars"))
        for item in items:
            make = item.attrs.get("make")
            if make and normalize_make(make) != make:
                item.attrs = item.attrs | {"make": normalize_make(make)}
                item.updated_at = Listing.updated_at  # дату обновления объявления не двигаем
                changed += 1
        db.commit()
    cache.invalidate_listings()
    print(f"Исправлено объявлений: {changed}")


if __name__ == "__main__":
    main()
