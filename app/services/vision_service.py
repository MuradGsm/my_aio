import base64
import io
import json
import logging
import re
from functools import lru_cache

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from PIL import Image, ImageOps

from app.categories import CATEGORIES
from app.core import cache
from app.core.config import settings

log = logging.getLogger(__name__)

BODIES = next(f["values"] for f in CATEGORIES["cars"]["fields"] if f["key"] == "body")
PROP_TYPES = next(f["values"] for f in CATEGORIES["realty"]["fields"] if f["key"] == "prop_type")
KINDS = ("car", "realty", "goods", "other")
MIME = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
KEYS = ("make", "model", "body", "color", "prop_type", "item", "brand")

MAX_SIDE = 768  # для распознавания хватает, а запрос становится в разы меньше и быстрее
JPEG_QUALITY = 80
CACHE_TTL = 60 * 60 * 24
CACHE_VERSION = "v1"  # меняйте при смене PROMPT или модели

PROMPT = """Посмотри на фото. Верни ТОЛЬКО JSON, без пояснений:
{"kind": "...", "make": null, "model": null, "body": null, "color": null, "prop_type": null, "item": null, "brand": null}
kind одно из: car (автомобиль), realty (квартира, дом, участок, здание), goods (предмет на продажу), other (люди, документы, всё неясное).
kind=car: make и model указывай ТОЛЬКО если виден логотип или шильдик с названием, либо автомобиль безошибочно узнаётся. Есть сомнение, ставь null. Не угадывай по силуэту. make и model латиницей (BMW, Camry). body одно из: __BODIES__. color по-русски.
kind=realty: prop_type одно из: __PROPS__, только если это очевидно по фото, иначе null.
kind=goods: item короткое название предмета по-русски («диван», «ноутбук»), brand только если виден логотип или надпись, color по-русски.
Не описывай людей и не читай документы. Ничего не выдумывай. Заполняй только поля своего kind, остальные null.""".replace(
    "__BODIES__", ", ".join(BODIES)
).replace("__PROPS__", ", ".join(PROP_TYPES))


class InvalidPhotoUrl(Exception):
    pass


@lru_cache
def _llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.vision_model,
        base_url=settings.llm_base_url,
        api_key=settings.nvidia_api_key,
        temperature=0,
        timeout=25,
        max_retries=0,
    )


def _photo_path(url: str):
    prefix = f"{settings.media_url}/photos/"
    name = url[len(prefix):] if url.startswith(prefix) else ""
    path = settings.media_dir / "photos" / name
    if not name or "/" in name or ".." in name or path.suffix not in MIME or not path.is_file():
        raise InvalidPhotoUrl(url)
    return path


def parse_photo_answer(raw: str) -> dict:
    """Ответ модели -> {'kind', 'make', 'model', 'body', 'color', 'prop_type', 'item', 'brand'}. Неизвестное = None."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        log.warning("Vision вернул не JSON: %s", raw[:200])
        data = {}
    if not isinstance(data, dict):
        data = {}

    def text(v):
        v = str(v).strip()[:60] if v else ""
        return None if v.lower() in ("", "null", "none", "unknown", "n/a") else v

    out = {k: text(data.get(k)) for k in KEYS}
    kind = data.get("kind")
    out["kind"] = kind if kind in KINDS else "other"
    if out["body"] not in BODIES:
        out["body"] = None
    if out["prop_type"] not in PROP_TYPES:
        out["prop_type"] = None
    allowed = {  # поля чужого kind отбрасываем
        "car": {"make", "model", "body", "color"},
        "realty": {"prop_type"},
        "goods": {"item", "brand", "color"},
        "other": set(),
    }[out["kind"]]
    return {"kind": out["kind"], **{k: (out[k] if k in allowed else None) for k in KEYS}}


def _small_jpeg_b64(path) -> str:
    """Уменьшает фото до MAX_SIDE и пересжимает в JPEG: меньше трафика и быстрее ответ модели."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        if im.mode != "RGB":
            im = im.convert("RGB")
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=JPEG_QUALITY)
    return base64.b64encode(buf.getvalue()).decode()


def read_photo(url: str) -> dict:
    """Что на фото: kind (car, realty, goods, other) и догадки по полям. Это догадка, не факт.
    Результат кэшируется по имени файла: оно случайное и уникальное для каждой загрузки."""
    path = _photo_path(url)
    key = f"vision:{CACHE_VERSION}:{path.name}"
    cached = cache.get_json(key)
    if cached is not None:
        return cached
    msg = HumanMessage(
        content=[
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{_small_jpeg_b64(path)}"}},
        ]
    )
    info = parse_photo_answer(_llm().invoke([msg]).text)
    cache.set_json(key, info, ttl=CACHE_TTL)
    return info


def warm_photo(url: str) -> None:
    """Запускается в фоне сразу после загрузки: к моменту сообщения подсказка уже в кэше."""
    try:
        read_photo(url)
    except Exception:
        log.warning("Предзапуск vision не удался: %s", url, exc_info=True)


def describe_photo(info: dict) -> str:
    """Короткий текст для агента: категория и догадки. Пустая строка, если ничего надёжного нет."""
    parts = []
    if info["kind"] == "car":
        parts.append("категория: Авто")
        if info["make"] or info["model"]:
            parts.append("марка/модель: " + " ".join(x for x in (info["make"], info["model"]) if x))
        if info["body"]:
            parts.append(f"кузов: {info['body']}")
        if info["color"]:
            parts.append(f"цвет: {info['color']}")
    elif info["kind"] == "realty":
        parts.append("категория: Недвижимость")
        if info["prop_type"]:
            parts.append(f"тип: {info['prop_type']}")
    elif info["kind"] == "goods":
        parts.append("категория: Товары")
        if info["item"]:
            parts.append(f"предмет: {info['item']}")
        if info["brand"]:
            parts.append(f"бренд: {info['brand']}")
        if info["color"]:
            parts.append(f"цвет: {info['color']}")
    return "; ".join(parts)


def read_car_photo(url: str) -> dict:
    """Старый интерфейс: {'make','model','body','color'}, неизвестное = None."""
    info = read_photo(url)
    return {k: info[k] for k in ("make", "model", "body", "color")}


def photo_exists(url: str) -> bool:
    try:
        _photo_path(url)
        return True
    except InvalidPhotoUrl:
        return False


if __name__ == "__main__":
    import sys

    print(read_photo(sys.argv[1]))