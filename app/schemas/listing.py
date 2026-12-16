import re


from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings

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

City = Literal["Баку", "Сумгаит", "Гянджа", "Мингечевир"]
ListingStatus = Literal["active", "sold", "hidden"]


class SellerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    phone: str


class ListingCreate(BaseModel):
    category: str = Field(examples=["cars"])          # slug категории
    title: str | None = Field(default=None, max_length=150)  # если пусто, соберём сами
    description: str = Field(default="", max_length=2000)
    price: Decimal = Field(gt=0, le=10_000_000)
    city: City
    attrs: dict = Field(default_factory=dict)         # поля категории (марка, год...)
    photos: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("photos")
    @classmethod
    def _check_photos(cls, v):
        return check_photo_urls(v)

class ListingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal | None = Field(default=None, gt=0, le=10_000_000)
    city: City | None = None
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
    owner_id: int | None = None
    seller: SellerOut | None = None
    title: str
    description: str
    price: Decimal
    currency: str
    city: str
    status: str
    attrs: dict
    photos: list[str] = Field(default_factory=list)
    created_at: datetime