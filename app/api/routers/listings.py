from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUserDep, DbDep, ListingServiceDep
from app.core.cities import cities_for_api
from app.core.config import settings
from app.core.locations import locations_for_api
from app.core.wishes import parse_wishes
from app.core.ratelimit import limit_auth, limit_listing, limit_phone
from app.models import Complex
from app.models.listing import Report
from app.services.trust_service import price_check
from app.services.price_service import PriceService
from app.services.stats_service import record
from app.schemas.listing import City, ComplexOut, ListingCreate, ListingOut, ListingUpdate
from app.services.listing_service import (
    CategoryNotFound,
    ForeignPhoto,
    InvalidAttrs,
    InvalidFilters,
    ListingBlocked,
    ListingNotFound,
    NotListingOwner,
)

router = APIRouter(prefix="/listings", tags=["listings"])


@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(data: ListingCreate, service: ListingServiceDep, current_user: CurrentUserDep):
    limit_listing(current_user.id)
    try:
        return service.create(data, owner_id=current_user.id)
    except ForeignPhoto as e:
        raise HTTPException(422, str(e))
    except CategoryNotFound:
        raise HTTPException(404, "Категория не найдена")
    except InvalidAttrs as e:
        raise HTTPException(422, e.errors)


@router.get("/cities")
def list_cities():
    """Города и районы для форм и фильтров: [{"ru": "Баку", "az": "Bakı"}, ...]."""
    return cities_for_api()


@router.get("/locations")
def list_locations(db: DbDep):
    """Метро, посёлки Баку и справочник жилых комплексов для форм и фильтров."""
    complexes = db.scalars(select(Complex).order_by(Complex.name))
    return locations_for_api() | {
        "map": {"url": settings.map_tile_url, "attribution": settings.map_attribution},
        "complexes": [ComplexOut.model_validate(c).model_dump() for c in complexes],
    }


@router.get("/my", response_model=list[ListingOut])
def my_listings(service: ListingServiceDep, current_user: CurrentUserDep):
    return service.list_by_owner(current_user.id)


COMMON_PARAMS = {"category", "city", "price_min", "price_max", "sort", "limit", "offset", "q", "wishes"}


@router.get("", response_model=list[ListingOut])
def list_listings(
    request: Request,
    service: ListingServiceDep,
    category: str | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    city: City | None = None,
    price_min: Annotated[Decimal | None, Query(ge=0)] = None,
    price_max: Annotated[Decimal | None, Query(ge=0)] = None,
    sort: str = "newest",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    wishes: Annotated[str | None, Query(max_length=200)] = None,
):
    """q: слова для поиска по названию и описанию. Цена в AZN. Остальные параметры зависят от категории (см. /categories/{slug}):
    числовые поля -> <key>_min, <key>_max; остальные -> <key>. Несколько значений multi через запятую.
    Для любого раздела: metro, settlement (русское или азербайджанское название)."""
    if price_min is not None and price_max is not None and price_min > price_max:
        raise HTTPException(422, "price_min больше price_max")
    filters = {k: v for k, v in request.query_params.items() if k not in COMMON_PARAMS}
    try:
        wish_list = parse_wishes(wishes)
    except ValueError as e:
        raise HTTPException(422, str(e))
    try:
        found = service.search(
            category=category, city=city,
            price_min=price_min, price_max=price_max,
            limit=limit, offset=offset, sort=sort, filters=filters, q=(q or "").strip() or None,
            wishes=wish_list or None,
        )
        words = (q or "").strip()
        if offset == 0 and (words or (category and not found)):
            record(service.repo.db, "search" if found else "empty", category, words)
        return found
    except CategoryNotFound:
        raise HTTPException(404, "Категория не найдена")
    except InvalidFilters as e:
        raise HTTPException(422, str(e))


@router.get("/points")
def map_points(
    request: Request,
    service: ListingServiceDep,
    category: str | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    city: City | None = None,
    price_min: Annotated[Decimal | None, Query(ge=0)] = None,
    price_max: Annotated[Decimal | None, Query(ge=0)] = None,
):
    """Точки для карты (не больше 500, новые первыми). Фильтры те же, что у GET /listings, плюс bbox=юг,запад,север,восток."""
    if price_min is not None and price_max is not None and price_min > price_max:
        raise HTTPException(422, "price_min больше price_max")
    filters = {k: v for k, v in request.query_params.items() if k not in COMMON_PARAMS}
    try:
        return service.points(
            category=category, city=city, price_min=price_min, price_max=price_max,
            filters=filters, q=(q or "").strip() or None,
        )
    except CategoryNotFound:
        raise HTTPException(404, "Категория не найдена")
    except InvalidFilters as e:
        raise HTTPException(422, str(e))


@router.get("/salary")
def salary_estimate(
    db: DbDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    city: City | None = None,
    job_category: str | None = None,
):
    """Медиана зарплаты по вакансиям. Без профессии или сферы не считается; меньше 5 вакансий: пустой ответ."""
    q = (q or "").strip() or None
    if not (q or job_category):
        return {}
    filters = {"offer_type": "Вакансия", "job_category": job_category}
    try:
        est = PriceService(db).estimate(category="jobs", city=city, q=q, filters=filters)
    except CategoryNotFound:
        raise HTTPException(404, "Категория не найдена")
    except InvalidFilters as e:
        raise HTTPException(422, str(e))
    if est.scope not in ("exact", "any_city"):
        return {}
    return {"n": est.n, "median": est.median, "p25": est.p25, "p75": est.p75, "any_city": est.scope == "any_city"}


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, service: ListingServiceDep):
    listing = service.get(listing_id)
    if listing is None:
        raise HTTPException(404, "Объявление не найдено")
    return listing


@router.get("/{listing_id}/price-check")
def check_listing_price(listing_id: int, service: ListingServiceDep, db: DbDep):
    """Предупреждение покупателю, если цена недвижимости или машины сильно ниже похожих."""
    listing = service.get(listing_id)
    if listing is None:
        raise HTTPException(404, "Объявление не найдено")
    return price_check(db, listing)


@router.get("/{listing_id}/phone", dependencies=[Depends(limit_phone)])
def get_listing_phone(listing_id: int, service: ListingServiceDep, db: DbDep):
    listing = service.get(listing_id)
    if listing is None or listing.expired or listing.owner is None or not listing.owner.phone:
        raise HTTPException(404, "Номер не указан")
    phone = listing.owner.phone
    record(db, "phone", listing.category.slug)
    return {"phone": phone}


class ReportCreate(BaseModel):
    reason: Literal["fraud", "wrong_info", "sold", "duplicate", "offensive", "other"]
    comment: str = Field(default="", max_length=500)


@router.post("/{listing_id}/report", status_code=status.HTTP_201_CREATED)
def report_listing(
    listing_id: int,
    data: ReportCreate,
    service: ListingServiceDep,
    db: DbDep,
    current_user: CurrentUserDep,
):
    limit_auth((f"report:{current_user.id}", 10, 3600))
    listing = service.get(listing_id)
    if listing is None:
        raise HTTPException(404, "Объявление не найдено")
    if listing.owner_id == current_user.id:
        raise HTTPException(422, "Это ваше объявление")
    db.add(Report(listing_id=listing_id, user_id=current_user.id, reason=data.reason, comment=data.comment.strip()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Вы уже жаловались на это объявление")
    return {"message": "Жалоба отправлена"}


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
    except ListingBlocked:
        raise HTTPException(403, "Объявление заблокировано модератором")
    except ForeignPhoto as e:
        raise HTTPException(422, str(e))
    except InvalidAttrs as e:
        raise HTTPException(422, e.errors)


@router.post("/{listing_id}/renew", response_model=ListingOut)
def renew_listing(listing_id: int, service: ListingServiceDep, current_user: CurrentUserDep):
    """Продлевает объявление на полный срок от сегодняшнего дня."""
    try:
        return service.renew(listing_id, current_user.id)
    except ListingNotFound:
        raise HTTPException(404, "Объявление не найдено")
    except NotListingOwner:
        raise HTTPException(403, "Нет прав на изменение этого объявления")
    except ListingBlocked:
        raise HTTPException(403, "Объявление заблокировано модератором")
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