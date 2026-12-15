from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

MEDIA_ROOT = Path(__file__).resolve().parents[2] / "media" / "listings"
ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_BYTES = 8 * 1024 * 1024  # 8 MB


def save_listing_photo(file: UploadFile) -> dict[str, str]:
    ext = ALLOWED_TYPES.get(file.content_type or "")
    if not ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Поддерживаются только JPG, PNG и WEBP",
        )

    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Файл слишком большой (максимум 8 МБ)",
        )
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пустой файл",
        )

    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{ext}"
    target = MEDIA_ROOT / filename
    target.write_bytes(raw)

    return {
        "filename": filename,
        "url": f"/media/listings/{filename}",
        "path": str(target),
    }