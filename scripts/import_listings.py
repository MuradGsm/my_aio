"""Импорт каталога агентства или салона из Excel (.xlsx) или CSV.

    python -m scripts.import_listings файл.xlsx --category cars --owner email@example.com          # только проверка
    python -m scripts.import_listings файл.xlsx --category cars --owner email@example.com --apply  # загрузить

Первая строка: названия колонок. Общие: title, price, currency, city, description, metro.
Остальные колонки: ключ или название поля раздела, на русском или азербайджанском.
Несколько значений в ячейке разделяются «;». Владелец должен уже быть зарегистрирован.
"""
import argparse
import csv
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select

from app.categories import CATEGORIES
from app.core.db import SessionLocal
from app.models import Listing, User
from app.schemas.listing import ListingCreate
from app.services.listing_service import ListingService, clean_attrs

COMMON = ("title", "price", "currency", "city", "description", "metro")


def read_rows(path: Path) -> list[dict]:
    if path.suffix.lower() == ".xlsx":
        values = load_workbook(path, read_only=True, data_only=True).active.iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(values)]
        return [dict(zip(head, row)) for row in values if any(v not in (None, "") for v in row)]
    text = path.read_text(encoding="utf-8-sig")
    delimiter = ";" if text.split("\n", 1)[0].count(";") > text.split("\n", 1)[0].count(",") else ","
    return list(csv.DictReader(text.splitlines(), delimiter=delimiter))


def to_listing(slug: str, row: dict) -> ListingCreate:
    fields = {f["key"]: f for f in CATEGORIES[slug]["fields"]}
    names = {n.lower(): f["key"] for f in fields.values() for n in (f["key"], f["label"], f.get("label_az")) if n}
    data, attrs = {"category": slug}, {}
    for column, value in row.items():
        name = str(column).strip().lower()
        if value in (None, "") or not name:
            continue
        if name in COMMON:
            data[name] = value
        elif key := names.get(name):
            many = fields[key]["type"] in ("multi", "list")
            attrs[key] = [v.strip() for v in str(value).split(";") if v.strip()] if many else value
        else:
            raise ValueError(f"неизвестная колонка «{column}»")
    return ListingCreate(**data, attrs=attrs)


def run(db, path: Path, slug: str, owner: str, apply: bool) -> tuple[int, list[str]]:
    user = db.scalar(select(User).where(User.email == owner))
    if user is None:
        raise SystemExit(f"Пользователь {owner} не найден")
    service, done, errors = ListingService(db), 0, []
    for number, row in enumerate(read_rows(path), start=2):
        try:
            data = to_listing(slug, row)
            if data.title and db.scalar(select(Listing.id).where(
                    Listing.owner_id == user.id, Listing.title == data.title, Listing.price == data.price).limit(1)):
                raise ValueError("уже загружено (то же название и цена)")
            clean_attrs(CATEGORIES[slug]["fields"], data.attrs)  # поля проверяются и без --apply
            if apply:
                service.create(data, user.id)
            done += 1
        except Exception as e:  # одна плохая строка не должна останавливать импорт
            db.rollback()
            errors.append(f"строка {number}: {getattr(e, 'errors', None) if isinstance(getattr(e, 'errors', None), list) else e}")
    return done, errors


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("file", type=Path)
    args.add_argument("--category", required=True, choices=sorted(CATEGORIES))
    args.add_argument("--owner", required=True)
    args.add_argument("--apply", action="store_true")
    a = args.parse_args()
    with SessionLocal() as session:
        count, problems = run(session, a.file, a.category, a.owner, a.apply)
    print("\n".join(problems))
    print(f"{'Загружено' if a.apply else 'Готово к загрузке'}: {count}, с ошибками: {len(problems)}")
