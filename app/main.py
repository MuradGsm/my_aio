from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.routers import admin, applications, auth, categories, chat, chats, favorites, listings, media, messages, pages, subscriptions
from app.core import cache
from app.core.config import settings
from app.core.db import engine

BASE_DIR = Path(__file__).resolve().parent
settings.media_dir.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="aio.az",
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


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
        cache.client.ping()
        out["redis"] = "ok"
    except Exception:
        out["redis"] = "down"
    return out


app.include_router(auth.router)
app.include_router(applications.router)
app.include_router(subscriptions.router)
app.include_router(listings.router)
app.include_router(categories.router)
app.include_router(admin.router)
app.include_router(chat.router)
app.include_router(chats.router)
app.include_router(favorites.router)
app.include_router(messages.router)
app.include_router(media.router)
app.include_router(pages.router)
app.mount(settings.media_url, StaticFiles(directory=settings.media_dir), name="media")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")