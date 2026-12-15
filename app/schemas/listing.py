from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

City = Literal["Баку", "Сумгаит", "Гянджа", "Мингечевир"]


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
    created_at: datetime