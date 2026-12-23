"""Подписки на вакансии и напоминания об окончании срока. Запуск рассылки: python -m scripts.send_notifications"""
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.cities import normalize_city
from app.core.config import settings
from app.models.listing import Listing
from app.models.subscription import Subscription
from app.models.user import User
from app.repositories.listing_repo import ListingRepo, _active_where
from app.services.listing_service import InvalidFilters, parse_filters
from app.services.notify import send_email

REMIND_BEFORE = timedelta(days=3)
MAX_PER_USER = 10
_COMMON = ("q", "city", "price_min", "price_max")


def _url(path: str) -> str:
    return settings.public_url.rstrip("/") + path


class SubscriptionService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ListingRepo(db)

    def _where(self, params: dict) -> dict:
        """Параметры поиска в условия репозитория. ValueError, если они неверны."""
        cat = self.repo.get_category("jobs")
        try:
            prices = {k: Decimal(params[k]) if params.get(k) else None for k in ("price_min", "price_max")}
        except InvalidOperation:
            raise InvalidFilters("Зарплата должна быть числом") from None
        city = normalize_city(params["city"]) if params.get("city") else None
        filters = {k: v for k, v in params.items() if k not in _COMMON}
        return dict(category_id=cat.id, city=city, q=params.get("q") or None,
                    filters=parse_filters(cat.fields, filters), ids=None, **prices)

    def create(self, user_id: int, params: dict[str, str]) -> Subscription:
        params = {k: str(v).strip()[:100] for k, v in params.items() if str(v).strip() and k not in ("bbox", "wishes")}
        params["offer_type"] = "Вакансия"  # на резюме подписки нет
        self._where(params)
        mine = self.db.scalars(select(Subscription).where(Subscription.user_id == user_id)).all()
        if same := next((s for s in mine if s.params == params), None):
            return same
        if len(mine) >= MAX_PER_USER:
            raise InvalidFilters(f"Не больше {MAX_PER_USER} подписок")
        item = Subscription(user_id=user_id, params=params, token=secrets.token_urlsafe(24),
                            last_id=self.db.scalar(select(func.max(Listing.id))) or 0)
        self.db.add(item)
        self.db.commit()
        return item

    def send_digests(self) -> int:
        sent = 0
        subs = self.db.scalars(select(Subscription).join(User).where(~User.is_banned)).all()
        for sub in subs:
            try:
                where = self._where(sub.params)
            except (InvalidFilters, ValueError):  # поле убрали из раздела: подписка просто молчит
                continue
            stmt = _active_where(select(Listing.id, Listing.title), **where)
            rows = self.db.execute(stmt.where(Listing.id > sub.last_id, Listing.owner_id != sub.user_id)
                                   .order_by(Listing.id).limit(20)).all()
            if not rows:
                continue
            lines = [f"{r.title}: {_url(f'/listing/{r.id}')}" for r in rows]
            lines.append(f"Отписаться: {_url(f'/subscriptions/unsubscribe?token={sub.token}')}")
            send_email(sub.user.email, "Новые вакансии по вашей подписке", "\n".join(lines))
            sub.last_id = rows[-1].id
            self.db.commit()
            sent += 1
        return sent

    def send_reminders(self) -> int:
        now = datetime.now(timezone.utc)
        items = self.db.scalars(
            select(Listing).join(User, User.id == Listing.owner_id)
            .where(Listing.status == "active", ~User.is_banned, Listing.reminded_at.is_(None),
                   Listing.expires_at > now, Listing.expires_at <= now + REMIND_BEFORE)
        ).all()
        for item in items:
            send_email(item.owner.email, "Срок объявления скоро истечёт",
                       f"{item.title}: продлите в «Моих объявлениях» {_url('/')}")
            item.reminded_at = now
            self.db.commit()
        return len(items)
