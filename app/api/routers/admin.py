"""Модерация. Все эндпоинты только для админов."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.services.stats_service import summary
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.api.deps import DbDep, get_admin_user
from app.core import cache
from app.models.complex import Complex
from app.models.listing import Listing, Report
from app.models.user import User
from app.schemas.listing import ComplexData, ComplexOut
from app.services.trust_service import find_duplicates

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(get_admin_user)])


def _user(u: User | None) -> dict | None:
    if u is None:
        return None
    return {"id": u.id, "email": u.email, "name": u.name, "is_admin": u.is_admin, "is_banned": u.is_banned}


def _listing(x: Listing) -> dict:
    return {
        "id": x.id, "title": x.title, "description": x.description, "price": None if x.price is None else str(x.price),
        "price_type": x.price_type, "currency": x.currency, "city": x.city, "status": x.status, "photos": x.photos,
        "owner": _user(x.owner),
    }


@router.get("/overview")
def overview(db: DbDep):
    reports = db.scalars(
        select(Report)
        .options(joinedload(Report.listing).joinedload(Listing.owner))
        .where(Report.status == "open")
        .order_by(Report.created_at)
        .limit(200)
    )
    blocked = db.scalars(
        select(Listing).options(joinedload(Listing.owner)).where(Listing.status == "blocked").order_by(Listing.id.desc())
    )
    banned = db.scalars(select(User).where(User.is_banned).order_by(User.id.desc()))
    return {
        "reports": [
            {"id": r.id, "reason": r.reason, "comment": r.comment, "created_at": r.created_at, "listing": _listing(r.listing)}
            for r in reports
        ],
        "blocked": [_listing(x) for x in blocked],
        "banned": [_user(u) for u in banned],
    }


@router.get("/duplicates")
def duplicates(db: DbDep, category: str = "realty"):
    """Похожие пары: why = photo, text и/или vin (авто). Лишнее объявление блокируется через /listings/{id}/block."""
    return [
        {"why": p["why"], "listings": [_listing(x) for x in p["listings"]]}
        for p in find_duplicates(db, category)
    ]


@router.post("/reports/{report_id}/dismiss", status_code=204)
def dismiss(report_id: int, db: DbDep):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(404, "Жалоба не найдена")
    report.status = "closed"
    db.commit()


@router.post("/listings/{listing_id}/block", status_code=204)
def block(listing_id: int, db: DbDep):
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(404, "Объявление не найдено")
    listing.status = "blocked"
    db.execute(update(Report).where(Report.listing_id == listing_id).values(status="closed"))
    db.commit()
    cache.invalidate_listings()


@router.post("/listings/{listing_id}/unblock", status_code=204)
def unblock(listing_id: int, db: DbDep):
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(404, "Объявление не найдено")
    if listing.status == "blocked":
        listing.status = "hidden"  # публиковать снова решает владелец
        db.commit()


def _set_ban(db, user_id: int, banned: bool) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    if banned and user.is_admin:
        raise HTTPException(422, "Админа забанить нельзя")
    user.is_banned = banned
    db.commit()
    cache.invalidate_listings()


@router.post("/users/{user_id}/ban", status_code=204)
def ban(user_id: int, db: DbDep):
    _set_ban(db, user_id, True)


@router.post("/users/{user_id}/unban", status_code=204)
def unban(user_id: int, db: DbDep):
    _set_ban(db, user_id, False)


class CompanyData(BaseModel):
    name: str = Field(min_length=2, max_length=80)


def _set_company(db, user_id: int, name: str | None) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    user.verified_company = name
    db.commit()
    cache.invalidate_listings()


@router.put("/users/{user_id}/company", status_code=204)
def verify_company(user_id: int, data: CompanyData, db: DbDep):
    """Отметить, что пользователь действительно представляет компанию. Документы проверяет админ."""
    _set_company(db, user_id, data.name.strip())


@router.delete("/users/{user_id}/company", status_code=204)
def unverify_company(user_id: int, db: DbDep):
    _set_company(db, user_id, None)


@router.get("/stats")
def stats(db: DbDep, days: int = 30):
    return summary(db, max(1, min(days, 90)))


def _commit_complex(db, item: Complex) -> Complex:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Комплекс с таким названием уже есть")
    cache.invalidate_listings()  # название и точка комплекса входят в выдачу
    db.refresh(item)
    return item


def _complex(db, complex_id: int) -> Complex:
    item = db.get(Complex, complex_id)
    if item is None:
        raise HTTPException(404, "Комплекс не найден")
    return item


@router.post("/complexes", response_model=ComplexOut, status_code=201)
def create_complex(data: ComplexData, db: DbDep):
    item = Complex(**data.model_dump())
    db.add(item)
    return _commit_complex(db, item)


@router.put("/complexes/{complex_id}", response_model=ComplexOut)
def replace_complex(complex_id: int, data: ComplexData, db: DbDep):
    item = _complex(db, complex_id)
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    return _commit_complex(db, item)


@router.delete("/complexes/{complex_id}", status_code=204)
def delete_complex(complex_id: int, db: DbDep):
    """Объявления остаются, у них просто убирается комплекс."""
    db.delete(_complex(db, complex_id))
    db.commit()
    cache.invalidate_listings()
