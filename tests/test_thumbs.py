from PIL import Image

from app.services.media_service import make_thumb


def test_thumbnail_is_small_copy_next_to_original(tmp_path):
    original = tmp_path / "a.jpg"
    Image.new("RGB", (2000, 1500), "red").save(original)
    with Image.open(make_thumb(original)) as img:
        assert img.size == (640, 480)
    with Image.open(original) as img:
        assert img.size == (2000, 1500)
