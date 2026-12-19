import json
import logging
from collections.abc import Iterator
from uuid import UUID, uuid4

from langchain_core.messages import AIMessageChunk, HumanMessage, ToolMessage

from app.agent import history
from app.agent.graph import graph
from app.core.db import SessionLocal
from app.services import chat_service
from app.services.vision_service import describe_photo, read_photo

log = logging.getLogger(__name__)

TEXTS = {
    "ru": {"photos": "Смотрю фото...", "error": "Не получилось ответить, попробуйте ещё раз"},
    "az": {"photos": "Şəkillərə baxıram...", "error": "Cavab vermək alınmadı, yenidən cəhd edin"},
}


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def photo_hint(photos: list[str]) -> str:
    """Пометка для агента: что vision увидел на первом фото. Это догадка."""
    try:
        seen = describe_photo(read_photo(photos[0]))
    except Exception:
        log.exception("Не удалось прочитать фото")
        return ""
    seen = seen or "ничего надёжно определить не удалось"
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
    message: str,
    session_id: UUID | None,
    photos: list[str] | None = None,
    user_id: int | None = None,
    lang: str = "ru",
) -> Iterator[str]:
    chat_id = session_id or uuid4()
    sid = str(chat_id)
    texts = TEXTS.get(lang, TEXTS["ru"])
    yield sse("session", {"session_id": sid})

    try:
        text = message
        if photos:
            history.save_photos(sid, photos)
            yield sse("status", {"text": texts["photos"]})
            text += photo_hint(photos)

        with SessionLocal() as db:
            old = chat_service.load_messages(db, chat_id)
        new = [HumanMessage(text)]
        reply: list[str] = []
        stream = graph.stream(
            {"messages": [*old, *new]},
            {"recursion_limit": 10, "configurable": {"authed": user_id is not None, "user_id": user_id, "lang": lang}},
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
                    reply.append(chunk.text)
                    yield sse("token", {"text": chunk.text})
            else:
                for update in payload.values():
                    for m in (update or {}).get("messages", []):
                        new.append(m)
                        if isinstance(m, ToolMessage) and m.artifact:
                            yield sse("action", with_photos(m.artifact, sid))
        with SessionLocal() as db:
            chat_service.save_turn(db, chat_id, user_id, message, "".join(reply), new)
    except Exception:
        log.exception("Ошибка агента")
        yield sse("error", {"message": texts["error"]})
    yield sse("done", {})