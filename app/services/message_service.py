"""Переписка покупателя с продавцом по объявлению."""
from datetime import datetime, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from ..models import Conversation, Message, User
from ..schemas.message import ConversationOut, LastMessage, MessageOut, ThreadOut
from .listing_service import ListingNotFound, ListingService

THREAD_LIMIT = 200


class CannotMessage(Exception):
    """Писать нельзя. Текст можно показать пользователю."""


class ConversationNotFound(Exception):
    pass


def _mine(user: User):
    return or_(Conversation.buyer_id == user.id, Conversation.seller_id == user.id)


class MessageService:
    def __init__(self, db: Session):
        self.db = db

    # ---------- доступ ----------

    def _conv(self, user: User, conv_id: int) -> Conversation:
        conv = self.db.scalar(
            select(Conversation)
            .options(joinedload(Conversation.listing), joinedload(Conversation.buyer), joinedload(Conversation.seller))
            .where(Conversation.id == conv_id, _mine(user))
        )
        if conv is None:  # чужая и несуществующая неразличимы
            raise ConversationNotFound(conv_id)
        return conv

    @staticmethod
    def _can_send(conv: Conversation, user: User) -> str | None:
        """Текст причины, почему писать нельзя, или None."""
        other = conv.seller if conv.buyer_id == user.id else conv.buyer
        if other.is_banned:
            return "Пользователь недоступен"
        if conv.listing is not None and conv.listing.status == "blocked":
            return "Объявление заблокировано модератором"
        return None

    # ---------- запись ----------

    def _add(self, conv: Conversation, user: User, body: str) -> Message:
        msg = Message(conversation_id=conv.id, sender_id=user.id, body=body)
        self.db.add(msg)
        conv.last_message_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(msg)
        return msg

    def start(self, buyer: User, listing_id: int, body: str) -> tuple[int, MessageOut]:
        listing = ListingService(self.db).get(listing_id)
        if listing is None:
            raise ListingNotFound(listing_id)
        if listing.owner_id is None:
            raise CannotMessage("У этого объявления нет продавца для переписки")
        if listing.owner_id == buyer.id:
            raise CannotMessage("Это ваше объявление")
        if listing.status != "active" or listing.expired:
            raise CannotMessage("Объявление уже не в продаже")
        self.db.execute(
            insert(Conversation)
            .values(
                listing_id=listing.id,
                listing_title=listing.title,
                buyer_id=buyer.id,
                seller_id=listing.owner_id,
            )
            .on_conflict_do_nothing(constraint="uq_conversations_listing_buyer")
        )
        self.db.commit()
        conv = self.db.scalar(
            select(Conversation)
            .options(joinedload(Conversation.listing), joinedload(Conversation.buyer), joinedload(Conversation.seller))
            .where(Conversation.listing_id == listing.id, Conversation.buyer_id == buyer.id)
        )
        if reason := self._can_send(conv, buyer):
            raise CannotMessage(reason)
        return conv.id, self._out_message(self._add(conv, buyer, body), buyer)

    def send(self, user: User, conv_id: int, body: str) -> MessageOut:
        conv = self._conv(user, conv_id)
        if reason := self._can_send(conv, user):
            raise CannotMessage(reason)
        return self._out_message(self._add(conv, user, body), user)

    # ---------- чтение ----------

    @staticmethod
    def _out_message(m: Message, user: User) -> MessageOut:
        return MessageOut(id=m.id, mine=m.sender_id == user.id, body=m.body, created_at=m.created_at, read=m.read_at is not None)

    def _out_conv(self, conv: Conversation, user: User, unread: int, last: Message | None) -> ConversationOut:
        buyer_side = conv.buyer_id == user.id
        listing = conv.listing
        photo = next((u for u in (listing.photos if listing else []) if u.startswith("/media/")), None)
        return ConversationOut(
            id=conv.id,
            listing_id=conv.listing_id,
            listing_title=listing.title if listing else conv.listing_title,
            listing_status=listing.status if listing else None,
            photo=photo,
            role="buyer" if buyer_side else "seller",
            with_name=(conv.seller if buyer_side else conv.buyer).name or "—",
            can_send=self._can_send(conv, user) is None,
            unread=unread,
            last=None if last is None else LastMessage(
                body=last.body, mine=last.sender_id == user.id, created_at=last.created_at
            ),
            last_message_at=conv.last_message_at,
        )

    def conversations(self, user: User, limit: int = 50, offset: int = 0) -> list[ConversationOut]:
        convs = list(self.db.scalars(
            select(Conversation)
            .options(joinedload(Conversation.listing), joinedload(Conversation.buyer), joinedload(Conversation.seller))
            .where(_mine(user))
            .order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
            .limit(limit)
            .offset(offset)
        ))
        if not convs:
            return []
        ids = [c.id for c in convs]
        unread = {
            conv_id: n
            for conv_id, n in self.db.execute(
                select(Message.conversation_id, func.count())
                .where(Message.conversation_id.in_(ids), Message.sender_id != user.id, Message.read_at.is_(None))
                .group_by(Message.conversation_id)
            )
        }
        last = {
            m.conversation_id: m
            for m in self.db.scalars(
                select(Message)
                .where(Message.conversation_id.in_(ids))
                .distinct(Message.conversation_id)
                .order_by(Message.conversation_id, Message.id.desc())
            )
        }
        return [self._out_conv(c, user, unread.get(c.id, 0), last.get(c.id)) for c in convs]

    def thread(self, user: User, conv_id: int, after: int = 0) -> ThreadOut:
        """Сообщения диалога. after: только новее этого id (для опроса). Входящие помечаются прочитанными."""
        conv = self._conv(user, conv_id)
        q = select(Message).where(Message.conversation_id == conv.id)
        if after:
            msgs = list(self.db.scalars(q.where(Message.id > after).order_by(Message.id).limit(THREAD_LIMIT)))
        else:
            msgs = list(reversed(list(self.db.scalars(q.order_by(Message.id.desc()).limit(THREAD_LIMIT)))))
        self.db.execute(
            update(Message)
            .where(Message.conversation_id == conv.id, Message.sender_id != user.id, Message.read_at.is_(None))
            .values(read_at=func.now())
        )
        self.db.commit()
        last = msgs[-1] if msgs else None
        return ThreadOut(
            conversation=self._out_conv(conv, user, 0, last),
            messages=[self._out_message(m, user) for m in msgs],
        )

    def unread_count(self, user: User) -> int:
        q = (
            select(func.count())
            .select_from(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(_mine(user), Message.sender_id != user.id, Message.read_at.is_(None))
        )
        return self.db.scalar(q) or 0
