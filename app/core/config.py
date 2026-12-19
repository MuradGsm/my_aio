from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # корень проекта


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", ".env.agent"), extra="ignore")

    nvidia_api_key: str = ""
    llm_base_url: str = "https://integrate.api.nvidia.com/v1"
    vision_model: str = ""

    database_url: str = "postgresql+psycopg://avto:avto@localhost:5432/avto"
    redis_url: str = "redis://localhost:6379/0"
    anthropic_api_key: str = ""
    secret_key: str = Field(min_length=32)

    # курс к манату, для фильтра и сортировки по цене (ЦБА на 15.12.2026)
    usd_rate: float = 1.70
    eur_rate: float = 1.8253

    # лимиты сообщений в чат
    chat_guest_per_minute: int = 5
    chat_guest_per_day: int = 30
    chat_user_per_minute: int = 20
    chat_user_per_day: int = 300

    # восстановление пароля. Без smtp_host ссылка печатается в консоль сервера
    public_url: str = "http://127.0.0.1:8000"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    media_dir: Path = BASE_DIR / "media"
    media_url: str = "/media"
    max_photo_mb: int = 5
    max_photos: int = 10
    allowed_photo_types: tuple[str, ...] = ("image/jpeg", "image/png", "image/webp")


settings = Settings()