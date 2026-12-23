from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.complex import Complex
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

    # None: бессрочно. Срок есть у разделов с lifetime_days (работа)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # прежние цены: [{price, currency, until}]
    price_history: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def expired(self) -> bool:
        return self.expires_at is not None and self.expires_at <= datetime.now(timezone.utc)

    @property
    def company_verified(self) -> bool:
        """Название в объявлении совпадает с компанией, которую админ подтвердил этому пользователю."""
        company = str((self.attrs or {}).get("company", "")).strip().casefold()
        verified = self.owner.verified_company if self.owner is not None else None
        return bool(company) and bool(verified) and company == verified.casefold()

    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)  # None при price_type="negotiable"
    price_type: Mapped[str] = mapped_column(String(12), default="fixed", server_default="fixed")  # fixed, negotiable
    currency: Mapped[str] = mapped_column(String(3), default="AZN")
    city: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active, sold, hidden

    # локация, общая для всех разделов (app/core/locations.py)
    metro: Mapped[str | None] = mapped_column(String(50), index=True, nullable=True)
    settlement: Mapped[str | None] = mapped_column(String(50), index=True, nullable=True)
    landmark: Mapped[str | None] = mapped_column(String(100), nullable=True)
    photo_hashes: Mapped[list | None] = mapped_column(JSONB, nullable=True)  # для поиска дублей
    lat: Mapped[float | None] = mapped_column(nullable=True)
    lon: Mapped[float | None] = mapped_column(nullable=True)

    complex_id: Mapped[int | None] = mapped_column(
        ForeignKey("complexes.id", ondelete="SET NULL"), index=True, nullable=True
    )
    complex: Mapped["Complex | None"] = relationship("Complex", lazy="joined")

    attrs: Mapped[dict] = mapped_column(JSONB, default=dict)  # поля категории
    photos: Mapped[list[str]] = mapped_column(JSONB, default=list)  # URL загруженных фото

    # Семантический поиск. deferred: вектор (4 КБ) не тянется в обычных запросах, только когда к нему обращаются
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), deferred=True, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(60), nullable=True)
    embedding_hash: Mapped[str | None] = mapped_column(String(40), nullable=True)  # хэш текста: не пересчитываем зря

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index(  # содержимое attrs ищется только через @>, для этого jsonb_path_ops меньше и быстрее
            "ix_listings_attrs", "attrs", postgresql_using="gin", postgresql_ops={"attrs": "jsonb_path_ops"}
        ),
        Index(
            "ix_listings_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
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