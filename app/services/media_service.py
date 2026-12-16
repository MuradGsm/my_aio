import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings


class InvalidPhoto(Exception):
    pass


EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _detect_mime(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def _validate(file: UploadFile) -> tuple[bytes, str]:
    limit = settings.max_photo_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    name = file.filename or "файл"
    if len(data) > limit:
        raise InvalidPhoto(f"{name}: больше {settings.max_photo_mb} МБ")
    mime = _detect_mime(data[:12])
    if mime is None or mime not in settings.allowed_photo_types:
        raise InvalidPhoto(f"{name}: нужен jpeg, png или webp")
    return data, mime


def save_photos(files: list[UploadFile]) -> list[str]:
    if not files:
        raise InvalidPhoto("Файлы не переданы")
    if len(files) > settings.max_photos:
        raise InvalidPhoto(f"Максимум {settings.max_photos} фото за раз")

    checked = [_validate(f) for f in files]  # сначала проверяем все, потом пишем

    folder: Path = settings.media_dir / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    urls = []
    for data, mime in checked:
        name = f"{uuid.uuid4().hex}.{EXT[mime]}"
        (folder / name).write_bytes(data)
        urls.append(f"{settings.media_url}/photos/{name}")
    return urls