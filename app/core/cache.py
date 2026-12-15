import hashlib
import json
import logging

from redis import Redis, RedisError

from app.core.config import settings

log = logging.getLogger(__name__)

client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_timeout=0.5,
    socket_connect_timeout=0.5,
)

VERSION_KEY = "listings:version"


def search_key(params: dict) -> str | None:
    try:
        version = client.get(VERSION_KEY) or "0"
    except RedisError as e:
        log.warning("Redis недоступен: %s", e)
        return None
    raw = json.dumps(params, sort_keys=True, default=str)
    return f"listings:search:v{version}:{hashlib.sha256(raw.encode()).hexdigest()}"


def get_json(key: str):
    try:
        value = client.get(key)
    except RedisError:
        return None
    return json.loads(value) if value else None


def set_json(key: str, value, ttl: int = 60) -> None:
    try:
        client.setex(key, ttl, json.dumps(value))
    except RedisError as e:
        log.warning("Не удалось записать кэш: %s", e)


def invalidate_listings() -> None:
    try:
        client.incr(VERSION_KEY)
    except RedisError as e:
        log.warning("Не удалось сбросить кэш: %s", e)