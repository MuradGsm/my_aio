import base64
import json
import mimetypes
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.core.config import settings

VISION_PROMPT = """Ты помощник маркетплейса объявлений в Азербайджане.
Посмотри на фото автомобиля и извлеки характеристики в строгий JSON без markdown-обёртки:
{
  "make": "марка латиницей, например Toyota, BMW, Mercedes-Benz или null",
  "model": "модель латиницей, например Camry, X5, E200 или null",
  "year": "примерный год выпуска (число) или null",
  "body": "одно из: Седан, Внедорожник, Хэтчбек или null",
  "fuel": "одно из: Бензин, Дизель, Гибрид или null",
  "gb": "одно из: Автомат, Механика или null",
  "color": "цвет кузова по-русски или null",
  "title": "короткий заголовок объявления по-русски",
  "description": "краткое описание состояния и внешнего вида по фото (1-2 предложения)"
}
Не придумывай то, чего не видно на фото — ставь null."""


def analyze_listing_photo(image_path: str | Path) -> dict:
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Файл не найден: {path}")

    mime, _ = mimetypes.guess_type(path.name)
    mime = mime or "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    data_url = f"data:{mime};base64,{b64}"

    llm = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        temperature=0,
    )

    msg = HumanMessage(
        content=[
            {"type": "text", "text": "Определи параметры автомобиля на фото."},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]
    )
    resp = llm.invoke([SystemMessage(content=VISION_PROMPT), msg])
    raw = resp.content if isinstance(resp.content, str) else str(resp.content)
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {"raw_text": raw}

    return {k: v for k, v in parsed.items() if v is not None and v != ""}