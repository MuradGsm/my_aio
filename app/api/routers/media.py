from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, status

from app.api.deps import CurrentUserDep
from app.core.config import settings
from app.core.ratelimit import limit_upload
from app.services.media_service import InvalidPhoto, save_photos
from app.services.vision_service import warm_photo

router = APIRouter(prefix="/upload", tags=["media"])


@router.post("/photos", status_code=status.HTTP_201_CREATED)
def upload_photos(files: list[UploadFile], user: CurrentUserDep, background: BackgroundTasks):
    limit_upload(user.id, min(len(files), settings.max_photos))
    try:
        urls = save_photos(files, user.id)
    except InvalidPhoto as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e
    # Агент смотрит только первое фото: распознаём его уже сейчас, пока пользователь печатает сообщение.
    background.add_task(warm_photo, urls[0])
    return {"urls": urls}