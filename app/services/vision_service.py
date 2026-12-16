import base64
import json
import logging
import re
from functools import lru_cache

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from app.core.config import settings

log = logging.getLogger(__name__)

BODIES = {"Седан", "Внедорожник", "Хэтчбек"}
MIME = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

PROMPT = """Посмотри на фото автомобиля. Верни ТОЛЬКО JSON, без пояснений:
{"make": "...", "model": "...", "body": "...", "color": "..."}
make и model указывай ТОЛЬКО если на фото виден логотип или шильдик с названием, либо автомобиль безошибочно узнаётся. Если есть сомнение, ставь null. Не угадывай по силуэту.
make и model латиницей (BMW, Camry). body одно из: Седан, Внедорожник, Хэтчбек.
color по-русски. Если это не автомобиль, всё null. Ничего не выдумывай."""


class InvalidPhotoUrl(Exception):
    pass


@lru_cache
def _llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.vision_model,
        base_url=settings.llm_base_url,
        api_key=settings.nvidia_api_key,
        temperature=0,
        timeout=60,
        max_retries=1,
    )


def _photo_path(url: str):
    prefix = f"{settings.media_url}/photos/"
    name = url[len(prefix):] if url.startswith(prefix) else ""
    path = settings.media_dir / "photos" / name
    if not name or "/" in name or ".." in name or path.suffix not in MIME or not path.is_file():
        raise InvalidPhotoUrl(url)
    return path


def read_car_photo(url: str) -> dict:
    """Возвращает {'make','model','body','color'}, неизвестное = None."""
    path = _photo_path(url)
    b64 = base64.b64encode(path.read_bytes()).decode()
    msg = HumanMessage(
        content=[
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:{MIME[path.suffix]};base64,{b64}"}},
        ]
    )
    raw = _llm().invoke([msg]).text
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        log.warning("Vision вернул не JSON: %s", raw[:200])
        data = {}
    out = {k: (data.get(k) or None) for k in ("make", "model", "body", "color")}
    if out["body"] not in BODIES:
        out["body"] = None
    return out

def photo_exists(url: str) -> bool:
    try:
        _photo_path(url)
        return True
    except InvalidPhotoUrl:
        return False

if __name__ == "__main__":
    import sys

    print(read_car_photo(sys.argv[1]))