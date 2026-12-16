import json
import logging
from collections.abc import Iterator
from uuid import uuid4

from langchain_core.messages import AIMessageChunk, HumanMessage, ToolMessage

from app.agent import history
from app.agent.graph import graph
from app.services.vision_service import read_car_photo

log = logging.getLogger(__name__)


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def photo_hint(photos: list[str]) -> str:
    """Пометка для агента: что vision увидел на первом фото. Это догадка."""
    try:
        info = read_car_photo(photos[0])
    except Exception:
        log.exception("Не удалось прочитать фото")
        return ""
    guess = []
    if info["make"] or info["model"]:
        guess.append("марка/модель: " + " ".join(x for x in (info["make"], info["model"]) if x))
    if info["body"]:
        guess.append(f"кузов: {info['body']}")
    if info["color"]:
        guess.append(f"цвет: {info['color']}")
    seen = "; ".join(guess) or "ничего надёжно определить не удалось"
    return (
        f"\n\n[Автоматическая пометка: продавец приложил фото ({len(photos)} шт.). "
        f"По первому фото предположительно: {seen}. "
        "Это догадка, а не факт: перед использованием спроси продавца, верно ли.]"
    )


def with_photos(artifact: dict, sid: str) -> dict:
    """В форму продажи добавляем фото сессии (ссылки не проходят через LLM)."""
    if artifact.get("type") != "sell_form":
        return artifact
    photos = history.load_photos(sid)
    if not photos:
        return artifact
    return {**artifact, "data": {**artifact["data"], "photos": photos}}


def stream_chat(
    message: str, session_id: str | None, photos: list[str] | None = None, authed: bool = False
) -> Iterator[str]:
    sid = session_id or str(uuid4())
    yield sse("session", {"session_id": sid})

    try:
        text = message
        if photos:
            history.save_photos(sid, photos)
            yield sse("status", {"text": "Смотрю фото..."})
            text += photo_hint(photos)

        old = history.load(sid)
        new = [HumanMessage(text)]
        stream = graph.stream(
            {"messages": [*old, *new]},
            {"recursion_limit": 10, "configurable": {"authed": authed}},
            stream_mode=["messages", "updates"],
        )
        for mode, payload in stream:
            if mode == "messages":
                chunk, meta = payload
                if (
                    isinstance(chunk, AIMessageChunk)
                    and meta.get("langgraph_node") == "agent"
                    and chunk.text
                ):
                    yield sse("token", {"text": chunk.text})
            else:
                for update in payload.values():
                    for m in (update or {}).get("messages", []):
                        new.append(m)
                        if isinstance(m, ToolMessage) and m.artifact:
                            yield sse("action", with_photos(m.artifact, sid))
        history.save_turn(sid, new)
    except Exception:
        log.exception("Ошибка агента")
        yield sse("error", {"message": "Не получилось ответить, попробуйте ещё раз"})
    yield sse("done", {})