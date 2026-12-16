from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from app.agent.runner import stream_chat
from app.api.deps import OptionalUserDep
from app.core.config import settings
from app.services.vision_service import photo_exists
from app.schemas.listing import PHOTO_URL_RE


router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None
    photos: list[str] = Field(default_factory=list, max_length=settings.max_photos)

    @field_validator("photos")
    @classmethod
    def check_photos(cls, v: list[str]) -> list[str]:
        for url in v:
            if not PHOTO_URL_RE.match(url):
                raise ValueError(f"Неверная ссылка на фото: {url}")
        return v


@router.post("")
def chat(data: ChatRequest, user: OptionalUserDep):
    missing = [p for p in data.photos if not photo_exists(p)]
    if missing:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Фото не найдены: {', '.join(missing)}")
    sid = str(data.session_id) if data.session_id else None
    return StreamingResponse(
        stream_chat(data.message, sid, data.photos, authed=user is not None),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )