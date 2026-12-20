"""История диалогов с агентом. Сам чат: POST /chat."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from pydantic import BaseModel

from app.api.deps import CurrentUserDep, DbDep
from app.services import chat_service
from app.services.chat_service import ChatNotFound

router = APIRouter(prefix="/chats", tags=["chats"])


class ChatOut(BaseModel):
    id: UUID
    title: str
    updated_at: datetime


class TurnOut(BaseModel):
    user: str
    reply: str
    actions: list[dict] = []  # catalog / sell_form / favorites, как приходили в SSE (у sell_form без фото сессии)


class ChatDetail(ChatOut):
    turns: list[TurnOut]


@router.get("", response_model=list[ChatOut])
def list_chats(
    db: DbDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return [ChatOut(id=c.id, title=c.title, updated_at=c.updated_at) for c in chat_service.list_chats(db, user.id, limit, offset)]


@router.get("/{chat_id}", response_model=ChatDetail)
def get_chat(chat_id: UUID, db: DbDep, user: CurrentUserDep):
    try:
        chat, turns = chat_service.get_chat(db, chat_id, user.id)
    except ChatNotFound:
        raise HTTPException(404, "Диалог не найден")
    return ChatDetail(
        id=chat.id, title=chat.title, updated_at=chat.updated_at,
        turns=[TurnOut(user=t.user_text, reply=t.reply, actions=chat_service.turn_actions(t)) for t in turns],
    )


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(chat_id: UUID, db: DbDep, user: CurrentUserDep):
    try:
        chat_service.delete_chat(db, chat_id, user.id)
    except ChatNotFound:
        raise HTTPException(404, "Диалог не найден")
    return Response(status_code=status.HTTP_204_NO_CONTENT)