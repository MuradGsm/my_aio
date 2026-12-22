"""Фото сессии чата в Redis (TTL 24ч). История диалогов лежит в Postgres: app/services/chat_service.py."""
import json
import logging

from redis import RedisError, WatchError

from app.core.cache import client
from app.core.config import settings

log = logging.getLogger(__name__)

TTL = 60 * 60 * 24


def _photos_key(session_id: str) -> str:
    return f"chat:{session_id}:photos"


def save_photos(session_id: str, photos: list[str]) -> None:
    key = _photos_key(session_id)
    limit = settings.max_photos
    try:
        for _ in range(3):
            with client.pipeline() as pipe:
                try:
                    pipe.watch(key)
                    raw = pipe.get(key)
                    current = json.loads(raw) if raw else []
                    merged = list(dict.fromkeys([*current, *photos]))[:limit]
                    pipe.multi()
                    pipe.setex(key, TTL, json.dumps(merged))
                    pipe.execute()
                    return
                except WatchError:
                    continue
        log.warning("Не удалось атомарно сохранить фото сессии %s после ретраев", session_id)
    except RedisError as e:
        log.warning("Не удалось сохранить фото сессии: %s", e)


def load_photos(session_id: str) -> list[str]:
    try:
        raw = client.get(_photos_key(session_id))
    except RedisError as e:
        log.warning("Не удалось прочитать фото сессии: %s", e)
        return []
    return json.loads(raw) if raw else []