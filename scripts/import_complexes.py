"""Загрузка жилых комплексов из CSV: python -m scripts.import_complexes файл.csv

Колонки: name, city (обязательные), metro, settlement, developer, year, lat, lon. Кодировка UTF-8, разделитель запятая.
Комплекс с тем же названием обновляется. Если в файле есть ошибка, не загружается ничего.
"""
import csv
import sys

from pydantic import ValidationError
from sqlalchemy import func, select

from app.core import cache
from app.core.db import SessionLocal
from app.models import Complex
from app.schemas.listing import ComplexData


def load(path: str) -> tuple[list[ComplexData], list[str]]:
    rows, errors = [], []
    with open(path, encoding="utf-8-sig", newline="") as f:  # utf-8-sig: CSV из Excel начинается с BOM
        for line, raw in enumerate(csv.DictReader(f), start=2):
            try:
                rows.append(ComplexData(**{k: v.strip() for k, v in raw.items() if k and v and v.strip()}))
            except (ValidationError, ValueError) as e:
                errors.append(f"строка {line}: {e}")
    return rows, errors


def save(rows: list[ComplexData]) -> tuple[int, int]:
    added = updated = 0
    with SessionLocal() as db:
        for data in rows:
            item = db.scalar(select(Complex).where(func.lower(Complex.name) == func.lower(data.name)))
            if item is None:
                db.add(Complex(**data.model_dump()))
                added += 1
            else:
                for key, value in data.model_dump().items():
                    setattr(item, key, value)
                updated += 1
            db.flush()  # повтор названия внутри файла становится обновлением
        db.commit()
    cache.invalidate_listings()
    return added, updated


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Использование: python -m scripts.import_complexes файл.csv")
    rows, errors = load(sys.argv[1])
    if errors:
        sys.exit("Ничего не загружено:\n" + "\n".join(errors))
    added, updated = save(rows)
    print(f"Добавлено: {added}, обновлено: {updated}")
