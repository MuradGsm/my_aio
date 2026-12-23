import math
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from ..categories import AGENT_HINTS, CATEGORIES
from ..core import cache
from ..core.config import settings
from ..core.locations import BAKU, NORMALIZERS
from ..core.makes import normalize_make
from ..core.wishes import matched
from ..models import Category, Complex, Listing
from ..repositories.listing_repo import ListingRepo
from ..schemas.listing import ListingCreate, ListingOut, ListingUpdate
from . import embedding_service
from .media_service import owns_photo
from .trust_service import photo_hashes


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


class ListingBlocked(Exception):
    pass


class InvalidFilters(Exception):
    pass


class InvalidAttrs(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


_HOST = re.compile(r"^[\w-]+(\.[\w-]+)+(:\d{1,5})?$")


def _clean_url(v) -> str:
    """Только http/https. Адрес без схемы получает https://. javascript:, data: и т.п. отклоняются."""
    s = str(v).strip()
    if not s or len(s) > 300 or re.search(r"\s", s):
        raise ValueError("неверная ссылка")
    low = s.lower()
    if re.match(r"^[a-z][a-z0-9+.-]*:", low) and not low.startswith(("http://", "https://")) and not re.match(r"^[\w.-]+:\d+", low):
        raise ValueError("только ссылки http и https")
    if not low.startswith(("http://", "https://")):
        s = "https://" + s
    host = urlparse(s).netloc.lower()
    if "@" in host or not _HOST.match(host):
        raise ValueError("неверная ссылка")
    return s


def _clean_list(f: dict, v) -> list[str]:
    raw = v if isinstance(v, list) else re.split(r"[\n;]+", str(v))
    items = list(dict.fromkeys(str(x).strip()[: f.get("max_len", 80)] for x in raw if str(x).strip()))
    if len(items) > f.get("max_items", 20):
        raise ValueError(f"не больше {f.get('max_items', 20)} пунктов")
    return items


_VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}")  # букв I, O, Q в VIN не бывает


def _clean_vin(v) -> str:
    vin = "".join(str(v).split()).upper()
    if not _VIN.fullmatch(vin):
        raise ValueError("17 латинских букв и цифр, без I, O и Q")
    return vin


def _clean_value(f: dict, v):
    """Приводит значение к типу поля. ValueError с текстом, если не подходит."""
    kind = f["type"]
    if kind in ("int", "float"):
        try:
            if isinstance(v, bool):
                raise ValueError
            v = int(v) if kind == "int" else float(str(v).replace(",", "."))
        except (TypeError, ValueError, OverflowError):
            raise ValueError("нужно число") from None
        if not math.isfinite(v):
            raise ValueError("нужно число")
        if v < f.get("min", v) or v > f.get("max", v):
            raise ValueError(f"от {f.get('min')} до {f.get('max')}")
        return v
    if kind == "bool":
        b = {"true": True, "1": True, "false": False, "0": False}.get(str(v).lower())
        if b is None:
            raise ValueError("нужно true или false")
        return b
    if kind == "enum":
        if v not in f["values"]:
            raise ValueError(f"одно из {', '.join(f['values'])}")
        return v
    if kind == "multi":
        items = v.split(",") if isinstance(v, str) else v
        if not isinstance(items, list) or any(x not in f["values"] for x in items):
            raise ValueError(f"значения из списка: {', '.join(f['values'])}")
        return list(dict.fromkeys(items))
    if kind == "url":
        return _clean_url(v)
    if kind == "list":
        return _clean_list(f, v)
    if f["key"] == "vin":
        return _clean_vin(v)
    text = str(v).strip()[: f.get("max_len", 60)]
    return normalize_make(text) if f["key"] == "make" else text


def is_active(f: dict, values: dict) -> bool:
    """Условное поле (show_if) активно, если все управляющие поля имеют нужные значения."""
    return all(values.get(k) in allowed for k, allowed in f.get("show_if", {}).items())


def clean_attrs(fields: list[dict], attrs: dict) -> dict:
    """Проверяет поля объявления по описанию категории и приводит типы.
    Поля с show_if вне условия не обязательны, их значения отбрасываются."""
    known = {f["key"]: f for f in fields}
    errors = [f"Неизвестное поле: {k}" for k in attrs if k not in known]
    out: dict = {}
    for key, f in known.items():
        if not is_active(f, out):  # управляющие поля стоят в списке выше, они уже в out
            continue
        v = attrs.get(key)
        label = f.get("label", key)
        if isinstance(v, str):
            v = v.strip()
        if v is None or v == "" or v == []:
            if f.get("required"):
                errors.append(f"Укажите поле: {label}")
            continue
        try:
            out[key] = _clean_value(f, v)
        except ValueError as e:
            errors.append(f"{label}: {e}")
    for key, f in known.items():  # lte: значение не больше другого поля (этаж <= этажей в здании)
        other = f.get("lte")
        if other and key in out and other in out and out[key] > out[other]:
            errors.append(f"{f.get('label', key)}: не больше, чем «{known[other].get('label', other)}»")
    if errors:
        raise InvalidAttrs(errors)
    return out


def parse_bbox(v) -> tuple[float, float, float, float]:
    """'40.35,49.80,40.45,49.95' -> область на карте (юг, запад, север, восток)."""
    try:
        south, west, north, east = (float(x) for x in str(v).split(","))
    except ValueError:
        raise InvalidFilters("bbox: нужно четыре числа: юг,запад,север,восток") from None
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):  # nan тоже не пройдёт
        raise InvalidFilters("bbox: неверные границы")
    return south, west, north, east


def parse_filters(fields: list[dict], raw: dict) -> list[tuple[str, str, object]]:
    """{'year_min': '2015', 'credit': 'true'} -> [(поле, операция, значение)]."""
    allowed: dict[str, tuple[dict, str]] = {}
    for f in fields:
        if f.get("no_filter") or f["type"] in ("url", "list"):  # свободный текст: ищется через q
            continue
        if f["type"] in ("int", "float"):
            allowed[f"{f['key']}_min"] = (f, "min")
            allowed[f"{f['key']}_max"] = (f, "max")
        else:
            allowed[f["key"]] = (f, {"str": "text"}.get(f["type"], "contains"))
    out = []
    for name, v in raw.items():
        if v is None or v == "" or v == []:
            continue
        if name in NORMALIZERS:  # метро и посёлок: колонки, общие для всех разделов
            try:
                out.append((name, "col", NORMALIZERS[name](v)))
            except ValueError as e:
                raise InvalidFilters(f"{name}: {e}") from None
            continue
        if name == "complex":  # жилой комплекс по названию
            out.append((name, "complex", str(v).strip()))
            continue
        if name == "bbox":
            out.append((name, "bbox", parse_bbox(v)))
            continue
        if name not in allowed:
            raise InvalidFilters(f"Неизвестный фильтр: {name}")
        f, op = allowed[name]
        try:
            value = _clean_value(f, v)
        except ValueError as e:
            raise InvalidFilters(f"{name}: {e}") from None
        if "also_match" in f:
            out.append((f["key"], "also", (value, *f["also_match"])))
        else:
            out.append((f["key"], op, value))
    by = {(k, op): v for k, op, v in out}
    for (k, op), v in by.items():
        if op == "min" and (k, "max") in by and v > by[k, "max"]:
            raise InvalidFilters(f"{k}_min больше {k}_max")
    return out


DEFAULT_PRICE_TYPES = ["fixed", "negotiable"]


def price_types_for(slug: str) -> list[str]:
    return CATEGORIES.get(slug, {}).get("price_types", DEFAULT_PRICE_TYPES)


def fit_price(slug: str, price: Decimal | None, price_type: str) -> tuple[Decimal | None, str]:
    """Приводит цену к правилам раздела. В разделах без цены (организации, рестораны) цена отбрасывается."""
    allowed = price_types_for(slug)
    if price_type not in allowed:
        if "fixed" in allowed:
            raise InvalidAttrs(["Для этого раздела такой тип цены не подходит"])
        return None, allowed[0]
    if price_type != "fixed":
        return None, price_type
    if price is None:
        raise InvalidAttrs(["Укажите цену или выберите «договорная»"])
    return price, price_type


def check_price_links(fields: list[dict], attrs: dict, price: Decimal | None) -> None:
    """gte_price: числовое поле не меньше цены (зарплата «до» не меньше зарплаты «от»)."""
    errors = [
        f"{f.get('label', f['key'])}: не меньше, чем цена"
        for f in fields
        if f.get("gte_price") and f["key"] in attrs and price is not None and Decimal(str(attrs[f["key"]])) < price
    ]
    if errors:
        raise InvalidAttrs(errors)


def resolve_price(listing: Listing, data: ListingUpdate) -> tuple[Decimal | None, str]:
    """Итоговые (price, price_type) после правки. Цена без типа в запросе значит fixed."""
    price = data.price if data.price is not None else listing.price
    if data.price_type is not None:
        price_type = data.price_type
    elif data.price is not None:
        price_type = "fixed"
    else:
        price_type = listing.price_type
    if price_type in ("negotiable", "none"):
        return None, price_type
    if price is None:
        raise InvalidAttrs(["Укажите цену или выберите «договорная»"])
    return price, price_type


LOCATION_KEYS = ("metro", "settlement", "landmark", "lat", "lon", "complex_id")


def check_location(city: str, location: dict) -> None:
    errors = []
    if city != BAKU and (location.get("metro") or location.get("settlement")):
        errors.append("Метро и посёлок указываются только для Баку")
    if (location.get("lat") is None) != (location.get("lon") is None):
        errors.append("Укажите обе координаты или ни одной")
    if errors:
        raise InvalidAttrs(errors)


def has_exact_location(slug: str, attrs: dict) -> bool:
    """Можно ли хранить точку и ориентир (exact_location в описании раздела)."""
    return is_active({"show_if": CATEGORIES.get(slug, {}).get("exact_location", {})}, attrs)


def drop_exact_location(slug: str, attrs: dict, location: dict) -> None:
    if not has_exact_location(slug, attrs):
        location |= {"lat": None, "lon": None, "landmark": None}


def check_complex(db: Session, slug: str, city: str, complex_id: int | None) -> None:
    if complex_id is None:
        return
    if not CATEGORIES.get(slug, {}).get("complexes"):
        raise InvalidAttrs(["В этом разделе жилой комплекс не указывается"])
    item = db.get(Complex, complex_id)
    if item is None:
        raise InvalidAttrs(["Такого жилого комплекса нет в справочнике"])
    if item.city != city:
        raise InvalidAttrs([f"Комплекс «{item.name}» находится в другом городе: {item.city}"])


def has_unit_price(slug: str) -> bool:
    """Раздел с ценой за м² (realty.PRICE_RULES)."""
    return "per_unit_default" in AGENT_HINTS.get(slug, {}).get("price_rules", {})


def _title_part(f: dict, v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f.get("title_fmt", "{}").format(v)


def build_title(category_title: str, fields: list[dict], attrs: dict) -> str:
    parts = [_title_part(f, attrs[f["key"]]) for f in fields if f.get("in_title") and f["key"] in attrs]
    return (" ".join(parts) or category_title)[:150]


def expiry_for(slug: str) -> datetime | None:
    days = CATEGORIES.get(slug, {}).get("lifetime_days")
    return datetime.now(timezone.utc) + timedelta(days=days) if days else None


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
        price, price_type = fit_price(cat.slug, data.price, data.price_type)
        check_price_links(cat.fields, attrs, price)
        location = {k: getattr(data, k) for k in LOCATION_KEYS}
        drop_exact_location(cat.slug, attrs, location)
        check_location(data.city, location)
        check_complex(self.repo.db, cat.slug, data.city, data.complex_id)
        title = data.title or build_title(cat.title, cat.fields, attrs)
        listing = Listing(
            category_id=cat.id,
            expires_at=expiry_for(cat.slug),
            owner_id=owner_id,
            title=title,
            description=data.description,
            price=price,
            price_type=price_type,
            currency=data.currency,
            city=data.city,
            **location,
            attrs=attrs,
            photos=data.photos,
            photo_hashes=photo_hashes(data.photos),
        )
        listing = self.repo.add(listing)
        cache.invalidate_listings()
        embedding_service.schedule(listing.id)
        return listing

    def get(self, listing_id: int) -> Listing | None:
        listing = self.repo.get(listing_id)
        if listing is None or listing.status in ("hidden", "blocked"):
            return None
        if listing.owner is not None and listing.owner.is_banned:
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
        if listing.status == "blocked" and data.status is not None:
            raise ListingBlocked(listing_id)
        category = self.repo.db.get(Category, listing.category_id)  # есть всегда: внешний ключ
        if data.photos is not None:
            check_photo_owner([u for u in data.photos if u not in listing.photos], user_id)
        price, price_type = fit_price(category.slug, *resolve_price(listing, data))
        # поля, убранные из раздела (пол и возраст в вакансиях), не должны мешать правке старых объявлений
        known = {f["key"]: f for f in category.fields}
        stored = {k: v for k, v in listing.attrs.items() if k in known and is_active(known[k], listing.attrs)}
        attrs = clean_attrs(category.fields, {**stored, **data.attrs}) if data.attrs is not None else listing.attrs
        check_price_links(category.fields, attrs, price)
        city = data.city or listing.city
        sent = {k: getattr(data, k) for k in LOCATION_KEYS if k in data.model_fields_set}
        location = {k: getattr(listing, k) for k in LOCATION_KEYS} | sent
        if city != BAKU:  # объявление переехало из Баку: старые метро и посёлок убираем
            location |= {k: None for k in ("metro", "settlement") if k not in sent}
        old = listing.complex
        if old is not None and "complex_id" not in sent and old.city != city:  # переехало в другой город
            location["complex_id"] = None
        drop_exact_location(category.slug, attrs, location)
        check_location(city, location)
        check_complex(self.repo.db, category.slug, city, location["complex_id"])
        for key, value in location.items():
            setattr(listing, key, value)

        if data.attrs is not None:
            listing.attrs = attrs
        if data.title is not None:
            listing.title = data.title
        elif data.attrs is not None:
            listing.title = build_title(category.title, category.fields, attrs)

        if data.description is not None:
            listing.description = data.description
        new_currency = data.currency or listing.currency
        if listing.price is not None and (price != listing.price or new_currency != listing.currency):
            old = {"price": float(listing.price), "currency": listing.currency,
                   "until": datetime.now(timezone.utc).date().isoformat()}
            listing.price_history = [*(listing.price_history or []), old][-10:]
        listing.price, listing.price_type = price, price_type
        if data.currency is not None:
            listing.currency = data.currency
        if data.city is not None:
            listing.city = data.city
        if data.status is not None:
            listing.status = data.status
        if data.photos is not None:
            listing.photos = data.photos
            listing.photo_hashes = photo_hashes(data.photos)

        listing = self.repo.save(listing)
        cache.invalidate_listings()
        embedding_service.schedule(listing.id)
        return listing

    def renew(self, listing_id: int, user_id: int) -> Listing:
        listing = self._get_owned(listing_id, user_id)
        if listing.status == "blocked":
            raise ListingBlocked(listing_id)
        expires = expiry_for(listing.category.slug)
        if expires is None:
            raise InvalidAttrs(["У объявлений этого раздела нет срока"])
        listing.expires_at = expires
        listing.reminded_at = None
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
        if wishes := params.get("wishes"):
            for x in items:
                x.matched = matched(wishes, x.title, x.description, x.landmark)
        if key:
            cache.set_json(key, [x.model_dump(mode="json") for x in items])
        return items

    def _relevance(self, cat, city, price_min, price_max, parsed, q) -> list[int] | None:
        """Гибридная выдача (смысл + слова) для текстового запроса.
        None: выключено, запроса нет или эмбеддинг не получен. Тогда работает обычный поиск по словам."""
        if not (q and q.strip() and settings.semantic_search):
            return None
        qvec = embedding_service.embed_query(q)
        if qvec is None:
            return None
        ids = self.repo.relevance_ids(
            qvec=qvec, q=q, category_id=cat.id if cat else None, city=city,
            price_min=price_min, price_max=price_max, filters=parsed,
            max_distance=settings.semantic_max_distance,
        )
        return ids or None

    def points(
        self,
        category: str | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        filters: dict | None = None,
        q: str | None = None,
        limit: int = 500,
    ) -> dict:
        """Объявления для карты: те же условия, что у списка. total считает и объявления без точки."""
        cat = None
        if category:
            cat = self.repo.get_category(category)
            if cat is None:
                raise CategoryNotFound(category)
        parsed = parse_filters(cat.fields if cat else [], filters or {})
        ids = self._relevance(cat, city, price_min, price_max, parsed, q)
        where = dict(category_id=cat.id if cat else None, city=city, price_min=price_min,
                     price_max=price_max, filters=parsed, q=None if ids else q, ids=ids)
        points = self.repo.points(limit, **where)
        for p in points:
            retired = CATEGORIES.get(p["category"], {}).get("retired", ())
            p["attrs"] = {k: v for k, v in p["attrs"].items() if k not in retired}
        return {"points": points, "total": self.repo.count_active(**where)}

    def count(
        self,
        category: str | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        filters: dict | None = None,
        q: str | None = None,
        **_ignored,  # sort, limit и прочее из общих параметров поиска
    ) -> int:
        """Сколько активных объявлений подходит. Без загрузки самих объявлений."""
        cat = None
        if category:
            cat = self.repo.get_category(category)
            if cat is None:
                raise CategoryNotFound(category)
        parsed = parse_filters(cat.fields if cat else [], filters or {})
        key = cache.search_key(
            {"count": True, "category": category, "city": city, "price_min": price_min,
             "price_max": price_max, "filters": parsed, "q": q}
        )
        if key:
            cached = cache.get_json(key)
            if cached is not None:
                return int(cached)
        ids = self._relevance(cat, city, price_min, price_max, parsed, q)
        n = self.repo.count_active(
            category_id=cat.id if cat else None,
            city=city,
            price_min=price_min,
            price_max=price_max,
            filters=parsed,
            q=None if ids else q,
            ids=ids,
        )
        if key:
            cache.set_json(key, n)
        return n

    def count_mentions(self, wishes: list[str], category: str, city=None, price_min=None,
                       price_max=None, filters: dict | None = None, q: str | None = None, **_ignored) -> int:
        cat = self.repo.get_category(category)
        if cat is None:
            raise CategoryNotFound(category)
        parsed = parse_filters(cat.fields, filters or {})
        return self.repo.count_mentions(wishes, cat.id, city, price_min, price_max, parsed, q)

    def _search_db(
        self,
        category: str | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        limit: int = 20,
        offset: int = 0,
        sort: str = "newest",
        filters: dict | None = None,
        q: str | None = None,
        wishes: list[str] | None = None,
    ) -> list[Listing]:
        cat = None
        if category:
            cat = self.repo.get_category(category)
            if cat is None:
                raise CategoryNotFound(category)
        fields = cat.fields if cat else []

        sorts = {"newest", "price_asc", "price_desc"}
        if cat and has_unit_price(cat.slug):
            sorts |= {"unit_price_asc", "unit_price_desc"}
        sorts |= {f"{f['key']}_{d}" for f in fields if f.get("sortable") for d in ("asc", "desc")}
        if sort not in sorts:
            raise InvalidFilters(f"sort: одно из {', '.join(sorted(sorts))}")

        parsed = parse_filters(fields, filters or {})
        ids = self._relevance(cat, city, price_min, price_max, parsed, q)
        return self.repo.list_active(
            category_id=cat.id if cat else None,
            city=city,
            price_min=price_min,
            price_max=price_max,
            limit=max(1, min(limit, 50)),
            offset=max(0, offset),
            filters=parsed,
            sort=sort,
            q=None if ids else q,
            ids=ids,
            wishes=wishes,
        )