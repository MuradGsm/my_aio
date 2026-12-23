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

    # лимиты на показ телефонов (против сбора номеров ботами)
    phone_guest_per_hour: int = 10
    phone_guest_per_day: int = 30
    phone_user_per_hour: int = 30
    phone_user_per_day: int = 100

    # защита от ботов: регистрация по IP, фото и объявления по пользователю
    register_per_hour: int = 5
    register_per_day: int = 20
    upload_photos_per_hour: int = 60
    upload_photos_per_day: int = 200
    listings_per_hour: int = 20
    listings_per_day: int = 50
    # страницы /docs и /openapi.json: включать только при разработке
    docs_enabled: bool = False

    # карта. Сервер OpenStreetMap без гарантий и не для большой нагрузки: перед запуском можно заменить провайдера
    map_tile_url: str = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    map_attribution: str = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'

    # восстановление пароля. Без smtp_host ссылка печатается в консоль сервера
    # какие разделы показывать в меню, например "realty,cars,jobs"; пусто: все
    enabled_sections: str = ""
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

    # семантический поиск (pgvector). Оба флага выключены, пока не сделана миграция и не заполнены вектора:
    # 1) embed_index=true: новые объявления получают вектор; 2) python -m app.services.embedding_service;
    # 3) semantic_search=true: поиск начинает учитывать смысл
    embed_model: str = "baai/bge-m3"
    embed_dim: int = 1024  # размерность колонки в базе (миграция semantic_001); модель должна отдавать ровно столько
    # Провайдер эмбеддингов. По умолчанию тот же, что у чата. Подойдёт любой OpenAI-совместимый
    # (например, https://api.openai.com/v1 с моделью text-embedding-3-small).
    embed_base_url: str = ""
    embed_api_key: str = ""
    embed_send_dimensions: bool = False  # true: передавать dimensions=embed_dim (модели OpenAI v3 умеют отдавать 1024)
    embed_input_type: bool = False  # true: передавать input_type query/passage (нужно моделям nv-embedqa)
    embed_truncate_to_dim: bool = False  # true: длинный вектор (например, 4096) обрезается до embed_dim и нормируется (Matryoshka)
    embed_extra_body: dict = {}  # любые доп. поля запроса, JSON в .env, например {"modality": "text"}
    embed_index: bool = False
    semantic_search: bool = False
    semantic_max_distance: float = 0.55  # косинусное расстояние: дальше этого объявление не считается подходящим


settings = Settings()