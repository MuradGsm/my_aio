from decimal import Decimal

from sqlalchemy import Integer, select
from sqlalchemy.orm import Session, joinedload

from ..models import Category, Listing

year = Listing.attrs["year"].astext.cast(Integer)
km = Listing.attrs["km"].astext.cast(Integer)

SORTS = {
    "newest": Listing.created_at.desc(),
    "price_asc": Listing.price.asc(),
    "price_desc": Listing.price.desc(),
    "year_desc": year.desc().nulls_last(),
    "km_asc": km.asc().nulls_last(),
}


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
        attrs: dict | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        km_max: int | None = None,
        sort: str = "newest",
    ) -> list[Listing]:
        q = select(Listing).options(joinedload(Listing.owner)).where(Listing.status == "active")
        if category_id is not None:
            q = q.where(Listing.category_id == category_id)
        if city:
            q = q.where(Listing.city == city)
        if price_min is not None:
            q = q.where(Listing.price >= price_min)
        if price_max is not None:
            q = q.where(Listing.price <= price_max)
        if attrs:
            q = q.where(Listing.attrs.contains(attrs))
        if year_min is not None:
            q = q.where(year >= year_min)
        if year_max is not None:
            q = q.where(year <= year_max)
        if km_max is not None:
            q = q.where(km <= km_max)
        order = SORTS.get(sort, SORTS["newest"])
        q = q.order_by(order, Listing.id.desc()).limit(limit).offset(offset)
        return list(self.db.scalars(q))