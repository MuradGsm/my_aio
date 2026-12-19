from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import CurrentUserDep, DbDep
from app.core.ratelimit import limit_auth
from app.schemas.listing import ListingOut
from app.services.favorite_service import FavoriteService
from app.services.listing_service import ListingNotFound

router = APIRouter(prefix="/favorites", tags=["favorites"])


@router.get("", response_model=list[ListingOut])
def list_favorites(
    db: DbDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return FavoriteService(db).page(user.id, limit, offset)


@router.get("/ids", response_model=list[int])
def favorite_ids(db: DbDep, user: CurrentUserDep):
    """Id объявлений в избранном: по ним фронт красит сердечки."""
    return FavoriteService(db).ids(user.id)


@router.put("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def add_favorite(listing_id: int, db: DbDep, user: CurrentUserDep):
    limit_auth((f"fav:{user.id}", 60, 60))
    try:
        FavoriteService(db).add(user.id, listing_id)
    except ListingNotFound:
        raise HTTPException(404, "Объявление не найдено")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite(listing_id: int, db: DbDep, user: CurrentUserDep):
    FavoriteService(db).remove(user.id, listing_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
