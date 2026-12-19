from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Chat(Base):
    """Диалог с ИИ-агентом. id = session_id из запроса /chat.

    user_id пустой у гостя. Если гость вошёл посреди диалога, диалог переходит к нему.
    """

    __tablename__ = "chats"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChatTurn(Base):
    """Один обмен: сообщение пользователя и ответ агента."""

    __tablename__ = "chat_turns"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    user_text: Mapped[str] = mapped_column(Text)  # что написал пользователь (для показа)
    reply: Mapped[str] = mapped_column(Text, default="")  # что ответил агент (для показа)
    messages: Mapped[list] = mapped_column(JSONB)  # сообщения LangChain этого хода, для контекста LLM
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
