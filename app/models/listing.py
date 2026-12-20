from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.user import User


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    owner: Mapped["User | None"] = relationship("User")
    # joined: slug категории приезжает тем же запросом, он нужен фронту в любом списке объявлений
    category: Mapped["Category"] = relationship("Category", lazy="joined", innerjoin=True)

    @property
    def category_slug(self) -> str:
        return self.category.slug if self.category is not None else ""

    @property
    def seller(self) -> "User | None":
        return self.owner

    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)  # None при price_type="negotiable"
    price_type: Mapped[str] = mapped_column(String(12), default="fixed", server_default="fixed")  # fixed, negotiable
    currency: Mapped[str] = mapped_column(String(3), default="AZN")
    city: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active, sold, hidden

    attrs: Mapped[dict] = mapped_column(JSONB, default=dict)  # поля категории
    photos: Mapped[list[str]] = mapped_column(JSONB, default=list)  # URL загруженных фото

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("ix_listings_attrs", "attrs", postgresql_using="gin"),  # быстрый поиск внутри JSONB
        Index("ix_listings_cat_price", "category_id", "price"),
    )

class Report(Base):
    """Жалоба на объявление."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    reason: Mapped[str] = mapped_column(String(30))
    comment: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)  # open, closed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    listing: Mapped[Listing] = relationship()

    __table_args__ = (UniqueConstraint("listing_id", "user_id", name="uq_reports_listing_user"),)