"""Счётчики запросов в Redis."""
import logging

from fastapi import HTTPException, Request, status
from redis import RedisError

from app.api.deps import OptionalUserDep
from app.core.cache import client
from app.core.config import settings

log = logging.getLogger(__name__)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def hit(key: str, limit: int, window: int) -> int | None:
    """Считает попытку. None, если можно, иначе через сколько секунд повторить."""
    key = f"rl:{key}"
    pipe = client.pipeline()
    pipe.set(key, 0, ex=window, nx=True)
    pipe.incr(key)
    pipe.ttl(key)
    _, count, ttl = pipe.execute()
    return max(ttl, 1) if count > limit else None


def too_many(retry: int, message: str) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message, headers={"Retry-After": str(retry)})


def limit_chat(request: Request, user: OptionalUserDep) -> None:
    if user is not None:
        who, per_min, per_day = f"user:{user.id}", settings.chat_user_per_minute, settings.chat_user_per_day
    else:
        who, per_min, per_day = f"ip:{client_ip(request)}", settings.chat_guest_per_minute, settings.chat_guest_per_day
    try:
        if retry := hit(f"chat:min:{who}", per_min, 60):
            raise too_many(retry, f"Слишком часто. Попробуйте через {retry} сек.")
        if retry := hit(f"chat:day:{who}", per_day, 86400):
            hint = "" if user else " Войдите, чтобы продолжить."
            raise too_many(retry, "Дневной лимит сообщений исчерпан." + hint)
    except RedisError as e:
        # без счётчика не пускаем: каждый запрос стоит денег
        log.error("Rate limit недоступен: %s", e)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Чат временно недоступен.") from e


def limit_auth(*rules: tuple[str, int, int]) -> None:
    """rules: (ключ, лимит, окно в секундах). Если Redis лежит, вход не блокируем."""
    try:
        for key, limit, window in rules:
            if retry := hit(key, limit, window):
                raise too_many(retry, f"Слишком много попыток. Попробуйте через {-(-retry // 60)} мин.")
    except RedisError as e:
        log.warning("Rate limit недоступен: %s", e)


def limit_phone(request: Request, user: OptionalUserDep) -> None:
    ip = client_ip(request)
    if user is None:
        who, per_hour, per_day = f"ip:{ip}", settings.phone_guest_per_hour, settings.phone_guest_per_day
    else:
        who, per_hour, per_day = f"user:{user.id}", settings.phone_user_per_hour, settings.phone_user_per_day
    limit_auth((f"phone:hour:{who}", per_hour, 3600), (f"phone:day:{who}", per_day, 86400))


def limit_upload(user_id: int, files: int) -> None:
    """Считает каждый файл, а не запрос."""
    for _ in range(files):
        limit_auth(
            (f"upload:hour:{user_id}", settings.upload_photos_per_hour, 3600),
            (f"upload:day:{user_id}", settings.upload_photos_per_day, 86400),
        )


def limit_listing(user_id: int) -> None:
    limit_auth(
        (f"listing:hour:{user_id}", settings.listings_per_hour, 3600),
        (f"listing:day:{user_id}", settings.listings_per_day, 86400),
    )


def clear(key: str) -> None:
    try:
        client.delete(f"rl:{key}")
    except RedisError:
        pass
