import json
import logging
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from uuid import UUID, uuid4

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langgraph.errors import GraphRecursionError

from app.agent import history
from app.agent.graph import graph
from app.core.db import SessionLocal
from app.services import chat_service
from app.services.vision_service import describe_photo, read_photo

log = logging.getLogger(__name__)

VISION_TIMEOUT_SEC = 8.0
MAX_HISTORY_MESSAGES = 24
RECURSION_LIMIT = 15  # один круг route -> agent -> tools это 3 шага

# Один пул на процесс. Если vision не успел за таймаут, он дорабатывает в фоне и кладёт результат в кэш.
_vision_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="vision")

TEXTS = {
    "ru": {
        "photos": "Смотрю фото...",
        "error": "Не получилось ответить, попробуйте ещё раз",
        "loop": "Запрос потребовал слишком много шагов, уточните задачу и попробуйте снова.",
    },
    "az": {
        "photos": "Şəkillərə baxıram...",
        "error": "Cavab vermək alınmadı, yenidən cəhd edin",
        "loop": "Sorğu çox addım tələb etdi, sualı dəqiqləşdirib yenidən cəhd edin.",
    },
}


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _compute_vision_hint(photos: list[str]) -> str | None:
    try:
        info = read_photo(photos[0])
    except Exception:
        log.exception("Не удалось прочитать фото")
        return None
    seen = describe_photo(info) or "ничего надёжно определить не удалось"
    return (
        f"[Автоматическая пометка: продавец приложил фото ({len(photos)} шт.). "
        f"По первому фото предположительно: {seen}. "
        "Это догадка, а не факт: перед использованием спроси продавца, верно ли.]"
    )


def _trim_history(messages: list, limit: int = MAX_HISTORY_MESSAGES) -> list:
    if len(messages) <= limit:
        return messages
    trimmed = messages[-limit:]
    while trimmed and isinstance(trimmed[0], ToolMessage):
        trimmed.pop(0)
    return trimmed


def with_photos(artifact: dict, sid: str) -> dict:
    """В форму продажи добавляем фото сессии (ссылки не проходят через LLM)."""
    if artifact.get("type") != "sell_form":
        return artifact
    photos = history.load_photos(sid)
    if not photos:
        return artifact
    return {**artifact, "data": {**artifact["data"], "photos": photos}}


def _persist(chat_id: UUID, user_id: int | None, message: str, reply: str, msgs: list) -> bool:
    try:
        with SessionLocal() as db:
            chat_service.save_turn(db, chat_id, user_id, message, reply, msgs)
        return True
    except Exception:
        log.exception("Не удалось сохранить ход диалога (session=%s)", chat_id)
        return False


def stream_chat(
    message: str,
    session_id: UUID | None,
    photos: list[str] | None = None,
    user_id: int | None = None,
    lang: str = "ru",
) -> Iterator[str]:
    started = time.monotonic()
    chat_id = session_id or uuid4()
    sid = str(chat_id)
    texts = TEXTS.get(lang, TEXTS["ru"])
    yield sse("session", {"session_id": sid})

    user_msg = HumanMessage(message)
    new: list = [user_msg]
    reply: list[str] = []
    saved = False

    try:
        vision_future = None
        if photos:
            history.save_photos(sid, photos)
            yield sse("status", {"text": texts["photos"]})
            vision_future = _vision_pool.submit(_compute_vision_hint, photos)

        with SessionLocal() as db:
            old = _trim_history(chat_service.load_messages(db, chat_id))

        vision_hint = None
        if vision_future is not None:
            try:
                vision_hint = vision_future.result(timeout=VISION_TIMEOUT_SEC)
            except FutureTimeout:
                log.warning("Vision не успел за %.1fс (session=%s), продолжаю без подсказки", VISION_TIMEOUT_SEC, sid)

        seen_ids = {user_msg.id} if getattr(user_msg, "id", None) else set()
        need_gap = False  # между кругами «агент -> tool -> агент» ставим пробел, чтобы фразы не слипались

        stream = graph.stream(
            {"messages": [*old, user_msg], "vision_hint": vision_hint},
            {
                "recursion_limit": RECURSION_LIMIT,
                "configurable": {"authed": user_id is not None, "user_id": user_id, "lang": lang},
            },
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
                    text = chunk.text
                    if need_gap and reply and not reply[-1][-1:].isspace() and not text[:1].isspace():
                        text = " " + text
                    need_gap = False
                    reply.append(text)
                    yield sse("token", {"text": text})
            else:
                for update in payload.values():
                    for m in (update or {}).get("messages", []):
                        mid = getattr(m, "id", None)
                        if mid and mid in seen_ids:
                            continue
                        if mid:
                            seen_ids.add(mid)
                        new.append(m)
                        if isinstance(m, ToolMessage):
                            need_gap = True
                            if m.artifact:
                                yield sse("action", with_photos(m.artifact, sid))

        # Ответ уже отправлен. Если сохранение упало, пользователю об этом знать не нужно, это в логе.
        saved = _persist(chat_id, user_id, message, "".join(reply), new)
        log.info(
            "Чат завершён (session=%s, user_id=%s, lang=%s, elapsed_ms=%d, saved=%s)",
            sid, user_id, lang, int((time.monotonic() - started) * 1000), saved,
        )

    except GraphRecursionError:
        log.warning("Достигнут recursion_limit (session=%s, user_id=%s)", sid, user_id)
        yield sse("error", {"message": texts["loop"]})
    except Exception:
        log.exception("Ошибка агента (session=%s, user_id=%s)", sid, user_id)
        yield sse("error", {"message": texts["error"]})
    finally:
        if not saved and reply is not None:
            # Ошибка или клиент закрыл вкладку. Сохраняем вопрос и уже полученный текст. Незавершённые
            # вызовы tools в историю не кладём: модель не принимает tool_call без ответа.
            partial = "".join(reply)
            msgs = [user_msg, *([AIMessage(partial)] if partial else [])]
            _persist(chat_id, user_id, message, partial, msgs)
    yield sse("done", {})