from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from ..models import Favorite, Listing, User
from ..schemas.listing import ListingOut
from .listing_service import ListingNotFound, ListingService

# В избранном видны активные и проданные. Скрытые, заблокированные и объявления забаненных
# не показываем, но запись остаётся: если объявление вернут, оно снова появится.
VISIBLE = ("active", "sold")
MAX_IDS = 1000


def _visible_listing():
    return (
        Listing.status.in_(VISIBLE),
        or_(Listing.owner_id.is_(None), ~Listing.owner.has(User.is_banned)),
    )


class FavoriteService:
    def __init__(self, db: Session):
        self.db = db

    def add(self, user_id: int, listing_id: int) -> None:
        if ListingService(self.db).get(listing_id) is None:
            raise ListingNotFound(listing_id)
        self.db.execute(
            insert(Favorite)
            .values(user_id=user_id, listing_id=listing_id)
            .on_conflict_do_nothing(constraint="uq_favorites_user_listing")
        )
        self.db.commit()

    def remove(self, user_id: int, listing_id: int) -> None:
        self.db.execute(delete(Favorite).where(Favorite.user_id == user_id, Favorite.listing_id == listing_id))
        self.db.commit()

    def page(self, user_id: int, limit: int = 24, offset: int = 0) -> list[ListingOut]:
        q = (
            select(Listing)
            .join(Favorite, Favorite.listing_id == Listing.id)
            .options(joinedload(Listing.owner))
            .where(Favorite.user_id == user_id, *_visible_listing())
            .order_by(Favorite.created_at.desc(), Favorite.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return [ListingOut.model_validate(x) for x in self.db.scalars(q)]

    def ids(self, user_id: int) -> list[int]:
        q = (
            select(Favorite.listing_id)
            .join(Listing, Listing.id == Favorite.listing_id)
            .where(Favorite.user_id == user_id, *_visible_listing())
            .order_by(Favorite.created_at.desc(), Favorite.id.desc())
            .limit(MAX_IDS)
        )
        return list(self.db.scalars(q))

    def count(self, user_id: int) -> int:
        q = (
            select(func.count())
            .select_from(Favorite)
            .join(Listing, Listing.id == Favorite.listing_id)
            .where(Favorite.user_id == user_id, *_visible_listing())
        )
        return self.db.scalar(q) or 0
