"""Уменьшенные копии для уже загруженных фото: python -m scripts.make_thumbs"""
from app.core.config import settings
from app.services.media_service import make_thumb

done = 0
for path in (settings.media_dir / "photos").glob("*"):
    if path.is_file() and ".s." not in path.name and not path.with_name(f"{path.stem}.s{path.suffix}").exists():
        try:
            make_thumb(path)
            done += 1
        except OSError as e:
            print(f"{path.name}: {e}")
print(f"Готово копий: {done}")
