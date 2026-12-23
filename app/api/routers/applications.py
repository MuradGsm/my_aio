"""Отклики на вакансии: соискатель отправляет резюме, работодатель ведёт список."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUserDep, DbDep
from app.core.ratelimit import limit_auth
from app.models.application import Application
from app.models.listing import Listing
from app.models.user import User
from app.services.notify import send_email

router = APIRouter(prefix="/applications", tags=["applications"])


class ApplyIn(BaseModel):
    vacancy_id: int
    resume_id: int
    message: str = Field(default="", max_length=1000)


class StatusIn(BaseModel):
    status: Literal["viewed", "invited", "rejected"]


def _is(listing: Listing | None, offer_type: str) -> bool:
    return listing is not None and listing.category.slug == "jobs" and listing.attrs.get("offer_type") == offer_type


def _open(listing: Listing) -> bool:
    return listing.status == "active" and not listing.expired


def _base(a: Application) -> dict:
    return {
        "id": a.id, "status": a.status, "message": a.message, "created_at": a.created_at,
        "vacancy": {"id": a.vacancy_id, "title": a.vacancy.title, "open": _open(a.vacancy)},
    }


@router.post("", status_code=201)
def apply(data: ApplyIn, db: DbDep, user: CurrentUserDep):
    limit_auth((f"apply:min:{user.id}", 10, 60), (f"apply:day:{user.id}", 50, 86400))
    vacancy, resume = db.get(Listing, data.vacancy_id), db.get(Listing, data.resume_id)
    if not _is(vacancy, "Вакансия") or vacancy.owner is None or vacancy.owner.is_banned or not _open(vacancy):
        raise HTTPException(404, "Вакансия не найдена или уже закрыта")
    if vacancy.owner_id == user.id:
        raise HTTPException(422, "Это ваша вакансия")
    if not _is(resume, "Резюме") or resume.owner_id != user.id or not _open(resume):
        raise HTTPException(422, "Выберите своё активное резюме")
    item = Application(vacancy_id=vacancy.id, resume_id=resume.id, applicant_id=user.id, message=data.message.strip())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Вы уже откликались на эту вакансию")
    send_email(vacancy.owner.email, "Новый отклик на вакансию", vacancy.title)
    return _base(item)


@router.get("/mine")
def mine(db: DbDep, user: CurrentUserDep):
    rows = db.scalars(select(Application).where(Application.applicant_id == user.id)
                      .order_by(Application.id.desc()).limit(200))
    return [_base(a) for a in rows]


@router.get("/incoming")
def incoming(db: DbDep, user: CurrentUserDep):
    """Отклики на мои вакансии. Телефон и резюме видит только владелец вакансии."""
    rows = db.scalars(
        select(Application)
        .join(Listing, Listing.id == Application.vacancy_id)
        .join(User, User.id == Application.applicant_id)
        .where(Listing.owner_id == user.id, ~User.is_banned)
        .order_by(Application.id.desc())
        .limit(200)
    )
    return [
        _base(a) | {"name": a.applicant.name, "phone": a.applicant.phone, "resume": None if a.resume.status == "blocked" else {
            "title": a.resume.title, "city": a.resume.city, "description": a.resume.description,
            "price": None if a.resume.price is None else float(a.resume.price), "currency": a.resume.currency,
            "attrs": {k: v for k, v in a.resume.attrs.items() if k != "gender"},
        }}
        for a in rows
    ]


@router.patch("/{application_id}")
def set_status(application_id: int, data: StatusIn, db: DbDep, user: CurrentUserDep):
    item = db.get(Application, application_id)
    if item is None or item.vacancy.owner_id != user.id:
        raise HTTPException(404, "Отклик не найден")
    changed = item.status != data.status
    item.status = data.status
    db.commit()
    if changed and data.status in ("invited", "rejected"):
        subject = "Вас приглашают" if data.status == "invited" else "Ответ на ваш отклик"
        send_email(item.applicant.email, subject, item.vacancy.title)
    return _base(item)


@router.delete("/{application_id}", status_code=204)
def withdraw(application_id: int, db: DbDep, user: CurrentUserDep):
    item = db.get(Application, application_id)
    if item is None or item.applicant_id != user.id:
        raise HTTPException(404, "Отклик не найден")
    db.delete(item)
    db.commit()
