from decimal import Decimal

from sqlalchemy.orm import Session

from ..core import cache
from ..models import Category, Listing
from ..repositories.listing_repo import ListingRepo
from ..schemas.listing import ListingCreate, ListingOut, ListingUpdate
from .media_service import owns_photo


class CategoryNotFound(Exception):
    pass


class ListingNotFound(Exception):
    pass


class NotListingOwner(Exception):
    pass


class ForeignPhoto(Exception):
    pass


def check_photo_owner(urls: list[str], user_id: int) -> None:
    if not all(owns_photo(url, user_id) for url in urls):
        raise ForeignPhoto("Можно прикреплять только свои фото. Загрузите их заново.")


class InvalidAttrs(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def clean_attrs(fields: list[dict], attrs: dict) -> dict:
    """Проверяет поля объявления по описанию категории и приводит типы."""
    known = {f["key"]: f for f in fields}
    errors = [f"Неизвестное поле: {k}" for k in attrs if k not in known]
    out: dict = {}
    for key, f in known.items():
        v = attrs.get(key)
        label = f.get("label", key)
        if v is None or v == "":
            if f.get("required"):
                errors.append(f"Укажите поле: {label}")
            continue
        kind = f["type"]
        if kind == "int":
            try:
                v = int(v)
            except (TypeError, ValueError):
                errors.append(f"{label}: нужно число")
                continue
            if v < f.get("min", v) or v > f.get("max", v):
                errors.append(f"{label}: от {f.get('min')} до {f.get('max')}")
                continue
        elif kind == "enum":
            if v not in f["values"]:
                errors.append(f"{label}: одно из {', '.join(f['values'])}")
                continue
        else:
            v = str(v).strip()[:60]
        out[key] = v
    if errors:
        raise InvalidAttrs(errors)
    return out


def build_title(category_title: str, fields: list[dict], attrs: dict) -> str:
    parts = [str(attrs[f["key"]]) for f in fields if f.get("in_title") and f["key"] in attrs]
    return (" ".join(parts) or category_title)[:150]


class ListingService:
    def __init__(self, db: Session):
        self.repo = ListingRepo(db)

    def create(self, data: ListingCreate, owner_id: int | None = None) -> Listing:
        cat = self.repo.get_category(data.category)
        if cat is None:
            raise CategoryNotFound(data.category)
        if owner_id is not None:
            check_photo_owner(data.photos, owner_id)
        attrs = clean_attrs(cat.fields, data.attrs)
        title = data.title or build_title(cat.title, cat.fields, attrs)
        listing = Listing(
            category_id=cat.id,
            owner_id=owner_id,
            title=title,
            description=data.description,
            price=data.price,
            city=data.city,
            attrs=attrs,
            photos=data.photos,
        )
        listing = self.repo.add(listing)
        cache.invalidate_listings()
        return listing

    def get(self, listing_id: int) -> Listing | None:
        listing = self.repo.get(listing_id)
        if listing is None or listing.status == "hidden":
            return None
        return listing

    def list_by_owner(self, owner_id: int) -> list[ListingOut]:
        return [ListingOut.model_validate(x) for x in self.repo.list_by_owner(owner_id)]

    def _get_owned(self, listing_id: int, user_id: int) -> Listing:
        listing = self.repo.get(listing_id)
        if listing is None:
            raise ListingNotFound(listing_id)
        if listing.owner_id != user_id:
            raise NotListingOwner(listing_id)
        return listing

    def update(self, listing_id: int, user_id: int, data: ListingUpdate) -> Listing:
        listing = self._get_owned(listing_id, user_id)
        category = self.repo.db.get(Category, listing.category_id)  # есть всегда: внешний ключ
        if data.photos is not None:
            check_photo_owner([u for u in data.photos if u not in listing.photos], user_id)

        if data.attrs is not None:
            listing.attrs = clean_attrs(category.fields, {**listing.attrs, **data.attrs})

        if data.title is not None:
            listing.title = data.title
        elif data.attrs is not None:
            listing.title = build_title(category.title, category.fields, listing.attrs)

        if data.description is not None:
            listing.description = data.description
        if data.price is not None:
            listing.price = data.price
        if data.city is not None:
            listing.city = data.city
        if data.status is not None:
            listing.status = data.status
        if data.photos is not None:
            listing.photos = data.photos

        listing = self.repo.save(listing)
        cache.invalidate_listings()
        return listing

    def delete(self, listing_id: int, user_id: int) -> None:
        listing = self._get_owned(listing_id, user_id)
        self.repo.remove(listing)
        cache.invalidate_listings()

    def search(self, **params) -> list[ListingOut]:
        key = cache.search_key(params)
        if key:
            cached = cache.get_json(key)
            if cached is not None:
                return [ListingOut.model_validate(x) for x in cached]

        items = [ListingOut.model_validate(x) for x in self._search_db(**params)]
        if key:
            cache.set_json(key, [x.model_dump(mode="json") for x in items])
        return items

    def _search_db(
        self,
        category: str | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        limit: int = 20,
        offset: int = 0,
        make: str | None = None,
        model: str | None = None,
        gb: str | None = None,
        fuel: str | None = None,
        body: str | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        km_max: int | None = None,
        sort: str = "newest",
    ) -> list[Listing]:
        category_id = None
        if category:
            cat = self.repo.get_category(category)
            if cat is None:
                raise CategoryNotFound(category)
            category_id = cat.id

        exact = {"make": make, "model": model, "gb": gb, "fuel": fuel, "body": body}
        attrs = {k: v.strip() for k, v in exact.items() if v and v.strip()}

        return self.repo.list_active(
            category_id=category_id,
            city=city,
            price_min=price_min,
            price_max=price_max,
            limit=max(1, min(limit, 50)),
            offset=max(0, offset),
            attrs=attrs,
            year_min=year_min,
            year_max=year_max,
            km_max=km_max,
            sort=sort,
        )