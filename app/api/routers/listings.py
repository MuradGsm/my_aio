from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import CurrentUserDep, ListingServiceDep
from app.schemas.listing import City, ListingCreate, ListingOut, ListingUpdate
from app.services.listing_service import (
    CategoryNotFound,
    ForeignPhoto,
    InvalidAttrs,
    ListingNotFound,
    NotListingOwner,
)

router = APIRouter(prefix="/listings", tags=["listings"])


@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(data: ListingCreate, service: ListingServiceDep, current_user: CurrentUserDep):
    try:
        return service.create(data, owner_id=current_user.id)
    except ForeignPhoto as e:
        raise HTTPException(422, str(e))
    except CategoryNotFound:
        raise HTTPException(404, "Категория не найдена")
    except InvalidAttrs as e:
        raise HTTPException(422, e.errors)


@router.get("/my", response_model=list[ListingOut])
def my_listings(service: ListingServiceDep, current_user: CurrentUserDep):
    return service.list_by_owner(current_user.id)


@router.get("", response_model=list[ListingOut])
def list_listings(
    service: ListingServiceDep,
    category: str | None = None,
    city: City | None = None,
    price_min: Annotated[Decimal | None, Query(ge=0)] = None,
    price_max: Annotated[Decimal | None, Query(ge=0)] = None,
    make: str | None = None,
    model: str | None = None,
    gb: Literal["Автомат", "Механика"] | None = None,
    fuel: Literal["Бензин", "Дизель", "Гибрид"] | None = None,
    body: Literal["Седан", "Внедорожник", "Хэтчбек"] | None = None,
    year_min: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    year_max: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    km_max: Annotated[int | None, Query(ge=0, le=5_000_000)] = None,
    sort: Literal["newest", "price_asc", "price_desc", "year_desc", "km_asc"] = "newest",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    if price_min is not None and price_max is not None and price_min > price_max:
        raise HTTPException(422, "price_min больше price_max")
    if year_min is not None and year_max is not None and year_min > year_max:
        raise HTTPException(422, "year_min больше year_max")
    try:
        return service.search(
            category=category, city=city,
            price_min=price_min, price_max=price_max,
            limit=limit, offset=offset,
            make=make, model=model, gb=gb, fuel=fuel, body=body,
            year_min=year_min, year_max=year_max, km_max=km_max, sort=sort,
        )
    except CategoryNotFound:
        raise HTTPException(404, "Категория не найдена")


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, service: ListingServiceDep):
    listing = service.get(listing_id)
    if listing is None:
        raise HTTPException(404, "Объявление не найдено")
    return listing


@router.patch("/{listing_id}", response_model=ListingOut)
def update_listing(
    listing_id: int,
    data: ListingUpdate,
    service: ListingServiceDep,
    current_user: CurrentUserDep,
):
    try:
        return service.update(listing_id, current_user.id, data)
    except ListingNotFound:
        raise HTTPException(404, "Объявление не найдено")
    except NotListingOwner:
        raise HTTPException(403, "Нет прав на изменение этого объявления")
    except ForeignPhoto as e:
        raise HTTPException(422, str(e))
    except InvalidAttrs as e:
        raise HTTPException(422, e.errors)


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_listing(
    listing_id: int,
    service: ListingServiceDep,
    current_user: CurrentUserDep,
):
    try:
        service.delete(listing_id, current_user.id)
    except ListingNotFound:
        raise HTTPException(404, "Объявление не найдено")
    except NotListingOwner:
        raise HTTPException(403, "Нет прав на удаление этого объявления")
    return Response(status_code=status.HTTP_204_NO_CONTENT)