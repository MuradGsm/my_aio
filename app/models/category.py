from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True)  # "cars", "realty"
    title: Mapped[str] = mapped_column(String(100))
    # Описание полей категории, например:
    # [{"key": "year", "type": "int", "label": "Год"},
    #  {"key": "gb", "type": "enum", "values": ["Автомат", "Механика"]}]
    fields: Mapped[list] = mapped_column(JSONB, default=list)