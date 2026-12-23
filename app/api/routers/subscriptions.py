"""Подписки на вакансии."""
import html
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from app.api.deps import CurrentUserDep, DbDep
from app.models.subscription import Subscription
from app.services.listing_service import InvalidFilters
from app.services.subscription_service import SubscriptionService

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


def _page(text: str, form: str = "") -> str:
    return (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<meta name="robots" content="noindex"><title>aio.az</title>'
            f'<body style="font-family:sans-serif;padding:24px"><p>{text}</p>{form}<p><a href="/">aio.az</a></p>')


# переход по ссылке из письма ничего не удаляет: почтовые фильтры открывают ссылки сами
@router.get("/unsubscribe", response_class=HTMLResponse)
def unsubscribe_page(token: Annotated[str, Query(max_length=40)]):
    form = (f'<form method="post" action="/subscriptions/unsubscribe?token={html.escape(token)}">'
            '<button>Отписаться / Abunəlikdən çıx</button></form>')
    return _page("Отписаться от новых вакансий?", form)


@router.post("/unsubscribe", response_class=HTMLResponse)
def unsubscribe(token: Annotated[str, Query(max_length=40)], db: DbDep):
    item = db.scalar(select(Subscription).where(Subscription.token == token))
    if item is not None:
        db.delete(item)
        db.commit()
    return _page("Вы отписаны. Abunəlik ləğv edildi.")


@router.post("", status_code=201)
def subscribe(params: dict[str, str], db: DbDep, user: CurrentUserDep):
    try:
        item = SubscriptionService(db).create(user.id, params)
    except (InvalidFilters, ValueError) as e:
        raise HTTPException(422, str(e))
    return {"id": item.id, "params": item.params}


@router.get("")
def my_subscriptions(db: DbDep, user: CurrentUserDep):
    rows = db.scalars(select(Subscription).where(Subscription.user_id == user.id).order_by(Subscription.id.desc()))
    return [{"id": s.id, "params": s.params} for s in rows]


@router.delete("/{subscription_id}", status_code=204)
def delete_subscription(subscription_id: int, db: DbDep, user: CurrentUserDep):
    item = db.get(Subscription, subscription_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(404, "Подписка не найдена")
    db.delete(item)
    db.commit()
