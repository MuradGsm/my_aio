"""Простая статистика без персональных данных: что ищут, где пусто, сколько раз открыли телефон."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.event import Event

KEEP = timedelta(days=90)


def record(db: Session, kind: str, category: str | None = None, q: str | None = None) -> None:
    db.add(Event(kind=kind, category=(category or "")[:40], q=(q or "").strip().lower()[:100]))
    db.commit()


def summary(db: Session, days: int = 30) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    db.execute(delete(Event).where(Event.created_at < datetime.now(timezone.utc) - KEEP))
    db.commit()

    def top(column, kind):
        rows = db.execute(select(column, func.count()).where(Event.kind == kind, Event.created_at >= since, column != "")
                          .group_by(column).order_by(func.count().desc()).limit(20))
        return [{"value": v, "n": n} for v, n in rows]

    totals = dict(db.execute(select(Event.kind, func.count()).where(Event.created_at >= since).group_by(Event.kind)).all())
    return {"days": days, "totals": totals, "searches": top(Event.q, "search"), "not_found": top(Event.q, "empty"),
            "empty_sections": top(Event.category, "empty"), "phones": top(Event.category, "phone")}
