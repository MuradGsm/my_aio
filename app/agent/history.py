"""Фото сессии чата в Redis (TTL 24ч). История диалогов лежит в Postgres: app/services/chat_service.py."""
import json
import logging

from redis import RedisError

from app.core.cache import client
from app.core.config import settings

log = logging.getLogger(__name__)

TTL = 60 * 60 * 24


def _photos_key(session_id: str) -> str:
    return f"chat:{session_id}:photos"


def save_photos(session_id: str, photos: list[str]) -> None:
    try:
        merged = list(dict.fromkeys([*load_photos(session_id), *photos]))[: settings.max_photos]
        client.setex(_photos_key(session_id), TTL, json.dumps(merged))
    except RedisError as e:
        log.warning("Не удалось сохранить фото сессии: %s", e)


def load_photos(session_id: str) -> list[str]:
    try:
        raw = client.get(_photos_key(session_id))
    except RedisError as e:
        log.warning("Не удалось прочитать фото сессии: %s", e)
        return []
    return json.loads(raw) if raw else []
