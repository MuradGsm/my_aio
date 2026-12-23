"""Эмбеддинги объявлений и поисковых запросов для семантического поиска (pgvector).

Модель: baai/bge-m3 через NVIDIA API (OpenAI-совместимый /v1/embeddings). Она многоязычная, поэтому
запросы на русском, азербайджанском и транслитом попадают в одно векторное пространство.

Новые и изменённые объявления индексируются в фоне (schedule). Старые заполняются командой:
    python -m app.services.embedding_service
"""
import hashlib
import logging
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from openai import OpenAI
from sqlalchemy import func, or_, select, update

from ..core import cache
from ..core.config import settings
from ..core.db import SessionLocal
from ..models import Category, Listing

log = logging.getLogger(__name__)

MAX_TEXT = 3000  # символов; модель принимает до 8192 токенов, запас большой
BATCH = 32
QUERY_TTL = 60 * 60 * 24
QUERY_TIMEOUT = 6

_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="embed")


@lru_cache
def _client() -> OpenAI:
    return OpenAI(
        base_url=settings.embed_base_url or settings.llm_base_url,
        api_key=settings.embed_api_key or settings.nvidia_api_key,
        timeout=30,
        max_retries=1,
    )


def _shrink(v: list[float], dim: int) -> list[float]:
    """Первые dim чисел и нормировка: так модели с Matryoshka-обучением отдают вектор меньшей размерности."""
    if len(v) <= dim:
        return v
    head = v[:dim]
    norm = math.sqrt(sum(x * x for x in head)) or 1.0
    return [x / norm for x in head]


def embed(texts: list[str], query: bool = False) -> list[list[float]]:
    """Вектора для списка текстов в том же порядке. Бросает исключение при сбое API или неверной размерности.
    query=True для поискового запроса: часть моделей различает «запрос» и «документ»."""
    kwargs: dict = {"model": settings.embed_model, "input": texts, "encoding_format": "float"}
    extra: dict = dict(settings.embed_extra_body)
    if settings.embed_send_dimensions:
        kwargs["dimensions"] = settings.embed_dim
    if settings.embed_input_type:
        extra["input_type"] = "query" if query else "passage"
    if "nvidia.com" in (settings.embed_base_url or settings.llm_base_url):
        extra["truncate"] = "END"  # у NVIDIA длинный текст без этого даёт ошибку, а не обрезается
    if extra:
        kwargs["extra_body"] = extra
    # запрос пользователя ждёт недолго (при сбое поиск пойдёт по словам), массовая индексация может подождать
    resp = _client().with_options(timeout=QUERY_TIMEOUT if query else 30).embeddings.create(**kwargs)
    vectors = [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
    if settings.embed_truncate_to_dim:
        vectors = [_shrink(v, settings.embed_dim) for v in vectors]
    if len(vectors) != len(texts) or any(len(v) != settings.embed_dim for v in vectors):
        raise ValueError(f"эмбеддинг неверной размерности, ожидалось {settings.embed_dim}")
    return vectors


def _norm_query(q: str) -> str:
    return " ".join(q.lower().split())[:300]


def embed_query(q: str) -> list[float] | None:
    """Вектор поискового запроса с кэшем. None, если не получилось: тогда работает обычный поиск по словам."""
    text = _norm_query(q)
    if not text:
        return None
    key = f"emb:q:{settings.embed_model}:{hashlib.sha1(text.encode()).hexdigest()}"
    cached = cache.get_json(key)
    if cached is not None:
        return cached
    try:
        vec = embed([text], query=True)[0]
    except Exception as e:
        log.warning("Эмбеддинг запроса не получен, ищем по словам: %s", e)
        return None
    cache.set_json(key, vec, ttl=QUERY_TTL)
    return vec


def build_text(listing: Listing, category: Category) -> str:
    """Что именно превращается в вектор: категория, название, город, поля и описание. Цена не нужна, её ловят фильтры."""
    fields = {f["key"]: f for f in category.fields}
    parts = [category.title, listing.title, listing.city]
    if listing.metro:
        parts.append(f"метро {listing.metro}")
    if listing.settlement:
        parts.append(f"посёлок {listing.settlement}")
    if listing.landmark:
        parts.append(f"ориентир: {listing.landmark}")
    for key, value in (listing.attrs or {}).items():
        if key not in fields:  # поле убрано из раздела: в поиск по смыслу не идёт
            continue
        label = fields[key]["label"]
        if value is True:
            parts.append(label)
        elif value is False:
            parts.append(f"{label}: нет")
        elif isinstance(value, list):
            parts.append(f"{label}: {', '.join(map(str, value))}")
        else:
            parts.append(f"{label}: {value}")
    if listing.description:
        parts.append(listing.description.strip())
    return ". ".join(p for p in parts if p)[:MAX_TEXT]


def _hash(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def _store(db, listing_id: int, vector: list[float], text_hash: str) -> None:
    db.execute(
        update(Listing)
        .where(Listing.id == listing_id)
        # updated_at ставим сам в себя, иначе onupdate сдвинет «дату обновления» объявления
        .values(
            embedding=vector,
            embedding_model=settings.embed_model,
            embedding_hash=text_hash,
            updated_at=Listing.updated_at,
        )
    )


def index_listing(listing_id: int) -> bool:
    """Считает и сохраняет вектор одного объявления. False, если объявления нет или текст не изменился."""
    with SessionLocal() as db:
        listing = db.get(Listing, listing_id)
        if listing is None:
            return False
        text = build_text(listing, listing.category)
        h = _hash(text)
        if listing.embedding_hash == h and listing.embedding_model == settings.embed_model:
            return False  # поменяли только цену или статус: вектор тот же
        vec = embed([text])[0]
        _store(db, listing_id, vec, h)
        db.commit()
        return True


def _safe_index(listing_id: int) -> None:
    try:
        index_listing(listing_id)
    except Exception:
        log.warning("Не удалось построить эмбеддинг объявления %s, его добьёт backfill", listing_id, exc_info=True)


def schedule(listing_id: int) -> None:
    """Вызывается после создания и правки объявления. Работает в фоне и никогда не мешает ответу."""
    if settings.embed_index:
        try:
            _pool.submit(_safe_index, listing_id)
        except Exception:
            log.warning("Очередь эмбеддингов недоступна", exc_info=True)


def backfill(batch: int = BATCH) -> int:
    """Достраивает вектора там, где их нет или они от другой модели. Безопасно запускать повторно и из cron."""
    done = 0
    last_id = 0
    while True:
        with SessionLocal() as db:
            rows = list(
                db.scalars(
                    select(Listing)
                    .where(
                        Listing.id > last_id,
                        or_(Listing.embedding_hash.is_(None), Listing.embedding_model != settings.embed_model),
                    )
                    .order_by(Listing.id)
                    .limit(batch)
                )
            )
            if not rows:
                return done
            texts = [build_text(x, x.category) for x in rows]
            vectors = embed(texts)
            for x, t, v in zip(rows, texts, vectors):
                _store(db, x.id, v, _hash(t))
            db.commit()
            last_id = rows[-1].id
            done += len(rows)
            log.info("Эмбеддинги: готово %d", done)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not settings.nvidia_api_key:
        sys.exit("Нет NVIDIA_API_KEY в .env")
    total = backfill()
    print(f"Готово, объявлений: {total}")