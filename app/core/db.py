from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

# Пул рассчитан на параллельные чаты: граф, tools и API берут соединения одновременно.
# Если соединений нет дольше 5 с, лучше быстро получить ошибку, чем висеть полминуты.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=5,
    pool_recycle=1800,
    connect_args={"connect_timeout": 2},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """От этого класса наследуются все модели."""


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session