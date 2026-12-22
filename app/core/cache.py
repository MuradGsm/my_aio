import hashlib
import json
import logging
import time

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
VERSION_TTL = 2.0  # секунд держим версию в памяти процесса: убирает лишний запрос в Redis на каждый поиск

_version: tuple[str, float] = ("0", 0.0)


def _get_version() -> str:
    global _version
    value, at = _version
    now = time.monotonic()
    if at and now - at < VERSION_TTL:
        return value
    value = client.get(VERSION_KEY) or "0"
    _version = (value, now)
    return value


def search_key(params: dict) -> str | None:
    try:
        version = _get_version()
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
    global _version
    try:
        client.incr(VERSION_KEY)
        _version = ("0", 0.0)  # этот процесс сразу увидит новую версию
    except RedisError as e:
        log.warning("Не удалось сбросить кэш: %s", e)