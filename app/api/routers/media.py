from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.services.media_service import MEDIA_ROOT, save_listing_photo
from app.services.vision_service import analyze_listing_photo

router = APIRouter(prefix="/media", tags=["media"])


@router.post("/analyze-listing", status_code=status.HTTP_201_CREATED)
def analyze_listing_from_photo(file: UploadFile = File(...)):
    saved = save_listing_photo(file)
    try:
        suggested = analyze_listing_photo(saved["path"])
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка анализа изображения: {e}",
        ) from e

    return {
        "filename": saved["filename"],
        "url": saved["url"],
        "suggested": suggested,
    }