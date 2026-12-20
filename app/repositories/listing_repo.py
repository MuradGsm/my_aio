from decimal import Decimal

from sqlalchemy import Numeric, case, func, or_, select
from sqlalchemy.orm import Session, joinedload

from ..core.config import settings
from ..models import Category, Listing, User


def price_azn():
    """Цена в манатах: для фильтра и сортировки объявлений в разных валютах."""
    rate = case(
        (Listing.currency == "USD", Decimal(str(settings.usd_rate))),
        (Listing.currency == "EUR", Decimal(str(settings.eur_rate))),
        else_=Decimal(1),
    )
    return Listing.price * rate


def number(key: str):
    return Listing.attrs[key].astext.cast(Numeric)


def condition(key: str, op: str, value):
    if op == "min":
        return number(key) >= value
    if op == "max":
        return number(key) <= value
    if op == "text":  # без учёта регистра: bmw == BMW
        return func.lower(Listing.attrs[key].astext) == func.lower(value)
    return Listing.attrs.contains({key: value})  # enum, bool, multi (все отмеченные)


def _variants(word: str) -> list[str]:
    """Как ввели, нижний, ВЕРХНИЙ, С заглавной. В базах с локалью C ILIKE не сворачивает регистр кириллицы:
    без вариантов «электрик» не нашёл бы «Электрик». В обычных UTF-8 локалях лишние варианты безвредны."""
    return list(dict.fromkeys([word, word.lower(), word.upper(), word.capitalize()]))


def keywords(q: str):
    """Каждое слово (до 6) должно встретиться в названии или описании, без учёта регистра."""
    conds = []
    for word in q.split()[:6]:
        like_any = []
        for v in _variants(word):
            esc = v.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{esc}%"
            like_any += [Listing.title.ilike(pattern, escape="\\"), Listing.description.ilike(pattern, escape="\\")]
        conds.append(or_(*like_any))
    return conds


def ordering(sort: str):
    if sort == "newest":
        return Listing.created_at.desc()
    key, _, direction = sort.rpartition("_")
    col = price_azn() if key == "price" else number(key)
    return (col.desc() if direction == "desc" else col.asc()).nulls_last()


class ListingRepo:
    def __init__(self, db: Session):
        self.db = db

    def get_category(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def add(self, listing: Listing) -> Listing:
        self.db.add(listing)
        self.db.commit()
        self.db.refresh(listing)
        return listing

    def save(self, listing: Listing) -> Listing:
        self.db.add(listing)
        self.db.commit()
        self.db.refresh(listing)
        return listing

    def remove(self, listing: Listing) -> None:
        self.db.delete(listing)
        self.db.commit()

    def get(self, listing_id: int) -> Listing | None:
        q = select(Listing).options(joinedload(Listing.owner)).where(Listing.id == listing_id)
        return self.db.scalar(q)

    def list_by_owner(self, owner_id: int) -> list[Listing]:
        q = (
            select(Listing)
            .options(joinedload(Listing.owner))
            .where(Listing.owner_id == owner_id)
            .order_by(Listing.created_at.desc(), Listing.id.desc())
        )
        return list(self.db.scalars(q))

    def list_active(
        self,
        category_id: int | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        limit: int = 20,
        offset: int = 0,
        filters: list[tuple[str, str, object]] | None = None,
        sort: str = "newest",
        q: str | None = None,
    ) -> list[Listing]:
        stmt = select(Listing).options(joinedload(Listing.owner)).where(Listing.status == "active")
        stmt = stmt.where(or_(Listing.owner_id.is_(None), ~Listing.owner.has(User.is_banned)))
        if category_id is not None:
            stmt = stmt.where(Listing.category_id == category_id)
        if city:
            stmt = stmt.where(Listing.city == city)
        if price_min is not None:
            stmt = stmt.where(price_azn() >= price_min)
        if price_max is not None:
            stmt = stmt.where(price_azn() <= price_max)
        for key, op, value in filters or []:
            stmt = stmt.where(condition(key, op, value))
        for cond in keywords(q) if q else []:
            stmt = stmt.where(cond)
        stmt = stmt.order_by(ordering(sort), Listing.id.desc()).limit(limit).offset(offset)
        return list(self.db.scalars(stmt))