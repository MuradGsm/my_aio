"""Генерирует тестовые фото для объявлений без фото.

Запуск из ~/aio-az:  python -m scripts.seed_photos --limit 1
"""
import argparse
import base64
import sys
import time
import uuid

import httpx
from sqlalchemy import select

from app.core import cache
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Listing
from app.services.media_service import EXT, _detect_mime

BASE = "https://ai.api.nvidia.com/v1/genai/"
DEFAULT_MODEL = "black-forest-labs/flux-3-image-klein"
COLORS = ["white", "black", "silver", "dark gray", "red", "blue"]
VIEWS = [
    "front three-quarter view",
    "rear three-quarter view",
    "side view",
    "interior, dashboard and front seats",
]
BODY_EN = {"Седан": "sedan", "Внедорожник": "SUV", "Хэтчбек": "hatchback"}


def make_prompt(listing: Listing, view: str, branded: bool = True) -> str:
    a = listing.attrs
    color = COLORS[listing.id % len(COLORS)]
    body = BODY_EN.get(a.get("body", ""), "car")
    name = f"{a['make']} {a.get('model', '')}".strip() if branded else ""
    return (
        f"Photo of a used {color} {a.get('year', '')} {name} {body}, "
        f"{view}, parked on a street in Baku, Azerbaijan, daylight, realistic car listing photo, "
        "no text, no license plate"
    )


def generate(client: httpx.Client, model: str, prompt: str, seed: int) -> bytes | None:
    for attempt in range(4):
        try:
            r = client.post(BASE + model, json={"prompt": prompt})
        except httpx.TransportError:  # таймаут или обрыв сети, повторяем
            time.sleep(3 * (attempt + 1))
            continue
        if r.status_code == 429:  # лимит запросов
            time.sleep(5 * (attempt + 1))
            continue
        if r.is_error:
            raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
        data = r.json()
        art = (data.get("artifacts") or [{}])[0]
        b64 = art.get("base64") or (data.get("data") or [{}])[0].get("b64_json") or data.get("image")
        if not b64:
            if art.get("finishReason") == "CONTENT_FILTERED":
                return None  # фильтр модели отклонил промпт
            raise RuntimeError(f"Модель не вернула картинку: {art.get('finishReason') or list(data)}")
        return base64.b64decode(b64)
    raise RuntimeError("API не отвечает или лимит запросов, попробуйте позже")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-car", type=int, default=2, help=f"фото на машину (1-{len(VIEWS)})")
    ap.add_argument("--limit", type=int, default=0, help="сколько объявлений обработать, 0 = все")
    ap.add_argument("--force", action="store_true", help="заменить фото, даже если они уже есть")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="модель генерации на ai.api.nvidia.com")
    args = ap.parse_args()
    per_car = max(1, min(args.per_car, len(VIEWS)))

    if not settings.nvidia_api_key:
        sys.exit("Нет NVIDIA_API_KEY в .env.agent")

    folder = settings.media_dir / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {settings.nvidia_api_key}", "Accept": "application/json"}

    with SessionLocal() as db, httpx.Client(headers=headers, timeout=120) as client:
        listings = db.scalars(select(Listing).order_by(Listing.id)).all()
        todo = [x for x in listings if x.attrs.get("make") and (args.force or not x.photos)]
        if args.limit:
            todo = todo[: args.limit]
        print(f"К обработке: {len(todo)} объявлений")
        failed = []
        for n, listing in enumerate(todo, 1):
            urls, files, generic = [], [], 0
            try:
                for i, view in enumerate(VIEWS[:per_car]):
                    seed = listing.id * 10 + i
                    data = generate(client, args.model, make_prompt(listing, view), seed)
                    if data is None:  # фильтр не пропустил марку, рисуем без неё
                        generic += 1
                        data = generate(client, args.model, make_prompt(listing, view, branded=False), seed)
                    if data is None:
                        raise RuntimeError("фильтр отклонил даже общий промпт")
                    mime = _detect_mime(data[:12])
                    if mime not in EXT:
                        raise RuntimeError("API вернул не jpeg/png/webp")
                    name = f"{uuid.uuid4().hex}.{EXT[mime]}"
                    path = folder / name
                    path.write_bytes(data)
                    files.append(path)
                    urls.append(f"{settings.media_url}/photos/{name}")
            except (RuntimeError, httpx.HTTPError) as e:
                for p in files:  # убираем недописанные файлы этой машины
                    p.unlink(missing_ok=True)
                failed.append(listing.id)
                print(f"[{n}/{len(todo)}] id={listing.id} пропущено: {e}")
                continue
            listing.photos = urls
            db.commit()
            print(f"[{n}/{len(todo)}] id={listing.id} {listing.title}: {len(urls)} фото, без марки: {generic}")

    cache.invalidate_listings()
    if failed:
        print(f"Не удалось: {failed}. Запустите скрипт ещё раз, он возьмёт только их.")
    print("Готово")


if __name__ == "__main__":
    main()