import json
import logging
from collections.abc import Iterator
from uuid import uuid4

from langchain_core.messages import AIMessageChunk, HumanMessage, ToolMessage

from app.agent import history
from app.agent.graph import graph

log = logging.getLogger(__name__)


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_chat(message: str, session_id: str | None) -> Iterator[str]:
    sid = session_id or str(uuid4())
    yield sse("session", {"session_id": sid})

    old = history.load(sid)
    new = [HumanMessage(message)]
    try:
        stream = graph.stream(
            {"messages": [*old, *new]},
            {"recursion_limit": 10},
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
                            yield sse("action", m.artifact)
        history.save_turn(sid, new)
    except Exception:
        log.exception("Ошибка агента")
        yield sse("error", {"message": "Не получилось ответить, попробуйте ещё раз"})
    yield sse("done", {})