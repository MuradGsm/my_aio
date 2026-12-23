import re


from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.categories import CATEGORIES
from app.core.cities import normalize_city
from app.core.config import settings
from app.core.locations import normalize_metro, normalize_settlement
from app.core.scam import asks_money

PHOTO_URL_RE = re.compile(rf"^{re.escape(settings.media_url)}/photos/[0-9a-f]{{32}}\.(jpg|png|webp)$")


def check_photo_urls(urls: list[str] | None) -> list[str] | None:
    if urls is None:
        return None
    if len(set(urls)) != len(urls):
        raise ValueError("Фото повторяются")
    for url in urls:
        if not PHOTO_URL_RE.match(url):
            raise ValueError(f"Неверная ссылка на фото: {url}")
        if not (settings.media_dir / "photos" / url.rsplit("/", 1)[-1]).is_file():
            raise ValueError(f"Фото не найдено: {url}")
    return urls

City = Annotated[str, AfterValidator(normalize_city)]  # список в app/core/cities.py
# пустая строка значит «не указано» (в правке: убрать)
Metro = Annotated[str | None, AfterValidator(lambda v: normalize_metro(v) if v and v.strip() else None)]
Settlement = Annotated[str | None, AfterValidator(lambda v: normalize_settlement(v) if v and v.strip() else None)]
Landmark = Annotated[str | None, Field(max_length=100), AfterValidator(lambda v: (v or "").strip() or None)]
# границы Азербайджана с запасом
Lat = Annotated[float | None, Field(ge=38.3, le=42.0)]
Lon = Annotated[float | None, Field(ge=44.7, le=51.0)]
ListingStatus = Literal["active", "sold", "hidden"]
Currency = Literal["AZN", "USD", "EUR"]
PriceType = Literal["fixed", "negotiable", "none"]  # fixed: цена указана; negotiable: «договорная»; none: цена не применяется


class SellerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str  # телефон отдаётся отдельно: GET /listings/{id}/phone


class ComplexData(BaseModel):
    """Поля жилого комплекса: для админки и импорта из CSV."""

    name: Annotated[str, AfterValidator(str.strip), Field(min_length=2, max_length=100)]
    city: City
    metro: Metro = None
    settlement: Settlement = None
    developer: Annotated[str | None, Field(max_length=100), AfterValidator(lambda v: (v or "").strip() or None)] = None
    year: int | None = Field(default=None, ge=1950, le=2100)
    lat: Lat = None
    lon: Lon = None

    @model_validator(mode="after")
    def _check_point(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Укажите обе координаты или ни одной")
        return self


class ComplexOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    city: str
    metro: str | None = None
    settlement: str | None = None
    developer: str | None = None
    year: int | None = None
    lat: float | None = None
    lon: float | None = None


class ListingCreate(BaseModel):
    category: str = Field(examples=["cars"])          # slug категории
    title: str | None = Field(default=None, max_length=150)  # если пусто, соберём сами
    description: str = Field(default="", max_length=2000)
    price: Decimal | None = Field(default=None, gt=0, le=10_000_000)
    price_type: PriceType = "fixed"
    currency: Currency = "AZN"
    city: City
    metro: Metro = None
    settlement: Settlement = None
    landmark: Landmark = None
    lat: Lat = None
    lon: Lon = None
    complex_id: int | None = None
    attrs: dict = Field(default_factory=dict)         # поля категории (марка, год...)
    photos: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("photos")
    @classmethod
    def _check_photos(cls, v):
        return check_photo_urls(v)

    @model_validator(mode="after")
    def _check_price(self):
        if self.price_type in ("negotiable", "none"):
            self.price = None
        elif self.price is None:
            raise ValueError("Укажите цену или выберите «договорная»")
        return self

class ListingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal | None = Field(default=None, gt=0, le=10_000_000)
    price_type: PriceType | None = None
    currency: Currency | None = None
    city: City | None = None
    metro: Metro = None
    settlement: Settlement = None
    landmark: Landmark = None
    lat: Lat = None
    lon: Lon = None
    complex_id: int | None = None
    status: ListingStatus | None = None
    attrs: dict | None = None
    photos: list[str] | None = Field(default=None, max_length=10)

    @field_validator("photos")
    @classmethod
    def _check_photos(cls, v):
        return check_photo_urls(v)


class ListingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # можно строить прямо из модели

    id: int
    category_id: int
    # slug категории (cars, realty, ...). Из модели берётся category_slug; из кэша поиска прежних версий ключа нет
    category: str = Field(default="", validation_alias=AliasChoices("category_slug", "category"))
    owner_id: int | None = None
    seller: SellerOut | None = None
    title: str
    description: str
    price: Decimal | None = None
    price_type: str = "fixed"
    currency: str
    city: str
    metro: str | None = None
    settlement: str | None = None
    landmark: str | None = None
    lat: float | None = None
    lon: float | None = None
    complex: ComplexOut | None = None
    matched: list[str] = []  # какие пожелания покупателя упомянуты в объявлении
    status: str
    expires_at: datetime | None = None
    expired: bool = False
    price_history: list[dict] = []
    company_verified: bool = False
    money_request: bool = False  # в тексте вакансии просят деньги
    attrs: dict
    photos: list[str] = Field(default_factory=list)
    created_at: datetime

    @model_validator(mode="after")
    def _warn_money(self):
        if self.category == "jobs" and self.attrs.get("offer_type") == "Вакансия":
            self.money_request = asks_money(self.title, self.description)
        return self

    @model_validator(mode="after")
    def _drop_retired(self):
        retired = CATEGORIES.get(self.category, {}).get("retired", ())
        if retired:
            self.attrs = {k: v for k, v in self.attrs.items() if k not in retired}
        return self
