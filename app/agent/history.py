import json
import logging

from langchain_core.messages import BaseMessage, messages_from_dict, messages_to_dict
from redis import RedisError

from app.core.cache import client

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