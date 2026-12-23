import hashlib
import hmac
import io
import secrets
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps

from app.core.config import settings


class InvalidPhoto(Exception):
    pass


EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
FORMAT = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
MAX_PIXELS = 50_000_000
THUMB_SIZE = (640, 640)


def make_thumb(path: Path) -> Path:
    """Уменьшенная копия для карточек рядом с оригиналом: имя.s.расширение."""
    target = path.with_name(f"{path.stem}.s{path.suffix}")
    with Image.open(path) as img:
        img.thumbnail(THUMB_SIZE)
        img.save(target, icc_profile=img.info.get("icc_profile"))
    return target


def _sign(rand: str, user_id: int) -> str:
    msg = f"photo:{user_id}:{rand}".encode()
    return hmac.new(settings.secret_key.encode(), msg, hashlib.sha256).hexdigest()[:16]


def owns_photo(url: str, user_id: int) -> bool:
    stem = url.rsplit("/", 1)[-1].split(".", 1)[0]
    return len(stem) == 32 and hmac.compare_digest(stem[16:], _sign(stem[:16], user_id))


def _strip_metadata(data: bytes, mime: str) -> bytes:
    """Пересохраняет картинку без EXIF (в том числе без геолокации), поворот сохраняется."""
    with Image.open(io.BytesIO(data), formats=[FORMAT[mime], *(["MPO"] if mime == "image/jpeg" else [])]) as src:
        if src.width * src.height > MAX_PIXELS:
            raise ValueError("слишком большое разрешение")
        img = ImageOps.exif_transpose(src)
        icc = src.info.get("icc_profile")
        img.info.clear()
        out = io.BytesIO()
        opts = {} if mime == "image/png" else {"quality": 90}
        img.save(out, FORMAT[mime], icc_profile=icc, **opts)
        return out.getvalue()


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
    try:
        return _strip_metadata(data, mime), mime
    except Exception as e:
        raise InvalidPhoto(f"{name}: не удалось прочитать изображение") from e


def save_photos(files: list[UploadFile], user_id: int) -> list[str]:
    if not files:
        raise InvalidPhoto("Файлы не переданы")
    if len(files) > settings.max_photos:
        raise InvalidPhoto(f"Максимум {settings.max_photos} фото за раз")

    checked = [_validate(f) for f in files]  # сначала проверяем все, потом пишем

    folder: Path = settings.media_dir / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    urls = []
    for data, mime in checked:
        rand = secrets.token_hex(8)
        name = f"{rand}{_sign(rand, user_id)}.{EXT[mime]}"
        (folder / name).write_bytes(data)
        make_thumb(folder / name)
        urls.append(f"{settings.media_url}/photos/{name}")
    return urls