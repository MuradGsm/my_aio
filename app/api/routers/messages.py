from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUserDep, DbDep
from app.core.ratelimit import limit_auth
from app.schemas.message import ConversationOut, MessageIn, MessageOut, StartConversation, ThreadOut
from app.services.listing_service import ListingNotFound
from app.services.message_service import CannotMessage, ConversationNotFound, MessageService

router = APIRouter(prefix="/conversations", tags=["messages"])


def _limit(user_id: int) -> None:
    limit_auth((f"msg:min:{user_id}", 20, 60), (f"msg:day:{user_id}", 500, 86400))


@router.post("", status_code=status.HTTP_201_CREATED)
def start_conversation(data: StartConversation, db: DbDep, user: CurrentUserDep):
    """Первое сообщение продавцу. Если переписка по этому объявлению уже есть, сообщение уходит в неё."""
    _limit(user.id)
    try:
        conv_id, message = MessageService(db).start(user, data.listing_id, data.body)
    except ListingNotFound:
        raise HTTPException(404, "Объявление не найдено")
    except CannotMessage as e:
        raise HTTPException(422, str(e))
    return {"conversation_id": conv_id, "message": message}


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    db: DbDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return MessageService(db).conversations(user, limit, offset)


@router.get("/unread")
def unread(db: DbDep, user: CurrentUserDep):
    """Счётчик непрочитанных. Фронт опрашивает его раз в ~15 секунд."""
    return {"count": MessageService(db).unread_count(user)}


@router.get("/{conv_id}", response_model=ThreadOut)
def get_thread(
    conv_id: int,
    db: DbDep,
    user: CurrentUserDep,
    after: Annotated[int, Query(ge=0)] = 0,
):
    """Сообщения диалога; after=<id> отдаёт только новые. Входящие помечаются прочитанными."""
    try:
        return MessageService(db).thread(user, conv_id, after)
    except ConversationNotFound:
        raise HTTPException(404, "Переписка не найдена")


@router.post("/{conv_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def send_message(conv_id: int, data: MessageIn, db: DbDep, user: CurrentUserDep):
    _limit(user.id)
    try:
        return MessageService(db).send(user, conv_id, data.body)
    except ConversationNotFound:
        raise HTTPException(404, "Переписка не найдена")
    except CannotMessage as e:
        raise HTTPException(422, str(e))
