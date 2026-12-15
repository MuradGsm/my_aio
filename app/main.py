from pathlib import Path
import redis
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.db import engine
from app.core.config import settings
from app.api.routers import auth, listings, chat, media

BASE_DIR = Path(__file__).resolve().parent
MEDIA_DIR = BASE_DIR.parent / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Avto AI")
cache = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1)

app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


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


app.include_router(auth.router)
app.include_router(listings.router)
app.include_router(chat.router)
app.include_router(media.router)