"""Записывает категории из app/categories/ в базу. Объявления не трогает. Можно запускать повторно."""
from sqlalchemy import select

from app.categories import CATEGORIES
from app.core import cache
from app.core.db import SessionLocal
from app.models import Category


def main() -> None:
    with SessionLocal() as db:
        for slug, spec in CATEGORIES.items():
            cat = db.scalar(select(Category).where(Category.slug == slug))
            if cat is None:
                db.add(Category(slug=slug, title=spec["title"], fields=spec["fields"]))
            else:
                cat.title, cat.fields = spec["title"], spec["fields"]
            print(f"{slug}: {len(spec['fields'])} полей")
        db.commit()
    cache.invalidate_listings()


if __name__ == "__main__":
    main()
