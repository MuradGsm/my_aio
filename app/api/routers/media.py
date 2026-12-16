from fastapi import APIRouter, HTTPException, UploadFile, status

from app.api.deps import CurrentUserDep
from app.services.media_service import InvalidPhoto, save_photos

router = APIRouter(prefix="/upload", tags=["media"])


@router.post("/photos", status_code=status.HTTP_201_CREATED)
def upload_photos(files: list[UploadFile], user: CurrentUserDep):
    try:
        return {"urls": save_photos(files, user.id)}
    except InvalidPhoto as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e