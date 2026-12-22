"""История диалогов с агентом в Postgres."""
import re
from datetime import datetime, timezone
from uuid import UUID

from langchain_core.messages import BaseMessage, messages_from_dict, messages_to_dict
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import Chat, ChatTurn, User

MAX_TURNS = 10  # сколько последних обменов видит LLM
HISTORY_ACTIONS = {"catalog", "sell_form", "favorites"}


class ChatForbidden(Exception):
    """Диалог принадлежит другому пользователю."""


class ChatNotFound(Exception):
    pass


def _title(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:60]


def check_access(db: Session, chat_id: UUID, user: User | None) -> Chat | None:
    """Новый диалог: None. Чужой: ChatForbidden. Гостевой диалог может продолжить кто угодно с его id."""
    chat = db.get(Chat, chat_id)
    if chat is not None and chat.user_id is not None and (user is None or chat.user_id != user.id):
        raise ChatForbidden(str(chat_id))
    return chat


def load_messages(db: Session, chat_id: UUID, max_turns: int = MAX_TURNS) -> list[BaseMessage]:
    q = (
        select(ChatTurn.messages)
        .where(ChatTurn.chat_id == chat_id)
        .order_by(ChatTurn.id.desc())
        .limit(max_turns)
    )
    raw_turns = list(reversed(list(db.scalars(q))))
    messages: list[BaseMessage] = []
    for turn in raw_turns:
        if not turn:
            continue
        messages.extend(messages_from_dict(turn))
    return messages


def save_turn(
    db: Session,
    chat_id: UUID,
    user_id: int | None,
    user_text: str,
    reply: str,
    messages: list[BaseMessage],
) -> None:
    db.execute(
        insert(Chat)
        .values(id=chat_id, user_id=user_id, title=_title(user_text))
        .on_conflict_do_nothing(index_elements=[Chat.id])
    )
    chat = db.get(Chat, chat_id, populate_existing=True)
    if chat is None:
        db.rollback()
        raise ChatNotFound(str(chat_id))
    if chat.user_id is None and user_id is not None:
        chat.user_id = user_id
    elif chat.user_id is not None and chat.user_id != user_id:
        db.rollback()
        raise ChatForbidden(str(chat_id))
    chat.updated_at = datetime.now(timezone.utc)
    db.add(ChatTurn(chat_id=chat_id, user_text=user_text, reply=reply, messages=messages_to_dict(messages)))
    db.commit()


def turn_actions(turn: ChatTurn) -> list[dict]:
    """Карточки и каталог, которые агент показал в этом обмене. Лежат в artifact сохранённых ToolMessage."""
    out = []
    for m in turn.messages or []:
        art = (m.get("data") or {}).get("artifact") if m.get("type") == "tool" else None
        if isinstance(art, dict) and art.get("type") in HISTORY_ACTIONS:
            out.append(art)
    return out


def list_chats(db: Session, user_id: int, limit: int = 30, offset: int = 0) -> list[Chat]:
    q = (
        select(Chat)
        .where(Chat.user_id == user_id)
        .order_by(Chat.updated_at.desc(), Chat.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(q))


def _own(db: Session, chat_id: UUID, user_id: int) -> Chat:
    chat = db.get(Chat, chat_id)
    if chat is None or chat.user_id != user_id:
        raise ChatNotFound(str(chat_id))
    return chat


def get_chat(db: Session, chat_id: UUID, user_id: int) -> tuple[Chat, list[ChatTurn]]:
    chat = _own(db, chat_id, user_id)
    turns = list(db.scalars(select(ChatTurn).where(ChatTurn.chat_id == chat_id).order_by(ChatTurn.id)))
    return chat, turns


def delete_chat(db: Session, chat_id: UUID, user_id: int) -> None:
    chat = _own(db, chat_id, user_id)
    db.delete(chat)
    db.commit()