from sqlalchemy import Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Complex(Base):
    """Жилой комплекс из справочника. Заполняют админы (API или scripts/import_complexes.py)."""

    __tablename__ = "complexes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(50), index=True)
    metro: Mapped[str | None] = mapped_column(String(50), nullable=True)
    settlement: Mapped[str | None] = mapped_column(String(50), nullable=True)
    developer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year: Mapped[int | None] = mapped_column(nullable=True)  # год сдачи
    lat: Mapped[float | None] = mapped_column(nullable=True)
    lon: Mapped[float | None] = mapped_column(nullable=True)

    # «Sea View» и «sea view» это один комплекс
    __table_args__ = (Index("uq_complexes_name", func.lower(name), unique=True),)
