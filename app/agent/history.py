import json
import logging

from langchain_core.messages import BaseMessage, messages_from_dict, messages_to_dict
from redis import RedisError

from app.core.cache import client
from app.core.config import settings

log = logging.getLogger(__name__)

MAX_TURNS = 10
TTL = 60 * 60 * 24


def _key(session_id: str) -> str:
    return f"chat:{session_id}"


def load(session_id: str) -> list[BaseMessage]:
    try:
        turns = client.lrange(_key(session_id), 0, -1)
    except RedisError as e:
        log.warning("Не удалось прочитать историю: %s", e)
        return []
    messages = []
    for turn in turns:
        messages.extend(messages_from_dict(json.loads(turn)))
    return messages


def save_turn(session_id: str, messages: list[BaseMessage]) -> None:
    key = _key(session_id)
    try:
        pipe = client.pipeline()
        pipe.rpush(key, json.dumps(messages_to_dict(messages), ensure_ascii=False))
        pipe.ltrim(key, -MAX_TURNS, -1)
        pipe.expire(key, TTL)
        pipe.execute()
    except RedisError as e:
        log.warning("Не удалось сохранить историю: %s", e)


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