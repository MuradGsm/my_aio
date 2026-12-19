from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Сообщение пустое")
        return v


class StartConversation(MessageIn):
    listing_id: int


class MessageOut(BaseModel):
    id: int
    mine: bool
    body: str
    created_at: datetime
    read: bool


class LastMessage(BaseModel):
    body: str
    mine: bool
    created_at: datetime


class ConversationOut(BaseModel):
    id: int
    listing_id: int | None
    listing_title: str
    listing_status: str | None  # None: объявление удалено
    photo: str | None
    role: str  # "buyer": пишу продавцу, "seller": пишут мне
    with_name: str
    can_send: bool
    unread: int
    last: LastMessage | None
    last_message_at: datetime


class ThreadOut(BaseModel):
    conversation: ConversationOut
    messages: list[MessageOut]
