import redis
from fastapi import FastAPI
from sqlalchemy import text

from app.core.db import engine
from app.core.config import settings
from app.api.routers import listings

app = FastAPI(title="Avto AI")
cache = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1)


@app.get("/health")
def health():
    """Проверка, что API видит Postgres и Redis."""
    out = {"api": "ok"}
    try:
        with engine.connect() as c:
            c.execute(text("select 1"))
        out["postgres"] = "ok"
    except Exception:
        out["postgres"] = "down"
    try:
        cache.ping()
        out["redis"] = "ok"
    except Exception:
        out["redis"] = "down"
    return out


app.include_router(listings.router)