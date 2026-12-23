from PIL import Image, ImageDraw
from sqlalchemy import select

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Listing
from app.services.trust_service import find_duplicates, photo_hash

FLAT = {"prop_type": "Квартира", "deal": "Продажа", "rooms": 2, "area": 60}


def test_low_price_warning(client, make_user, make_listing):
    user, _ = make_user()
    cheap = make_listing(user, price=60_000, attrs=FLAT)["id"]
    normal = make_listing(user, price=120_000, attrs=FLAT)["id"]
    assert client.get(f"/listings/{cheap}/price-check").json() == {"low": False}  # мало похожих
    for _ in range(4):
        make_listing(user, price=120_000, attrs=FLAT)
    assert client.get(f"/listings/{cheap}/price-check").json() == {"low": True, "percent": 50, "n": 6}
    assert client.get(f"/listings/{normal}/price-check").json() == {"low": False}


def test_text_duplicates(make_user, make_listing):
    user, _ = make_user()
    text = "Светлая квартира рядом с парком, окна во двор, свежий ремонт"
    first = make_listing(user, description=text)["id"]
    second = make_listing(user, description=text + ".")["id"]
    make_listing(user, description="Совсем другое объявление про другую квартиру")
    with SessionLocal() as db:
        pairs = find_duplicates(db)
        assert [(p["why"], [x.id for x in p["listings"]]) for p in pairs] == [(["text"], [first, second])]


def test_photo_duplicates(make_user, make_listing, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "media_dir", tmp_path)
    (tmp_path / "photos").mkdir()
    img = Image.new("L", (400, 300), 0)
    draw = ImageDraw.Draw(img)
    for x, y in ((20, 20), (150, 90), (260, 180), (60, 200)):
        draw.rectangle((x, y, x + 90, y + 60), fill=60 + x // 2)
    img.save(tmp_path / "photos" / "a.png")
    img.resize((200, 150)).convert("RGB").save(tmp_path / "photos" / "b.jpg", quality=60)
    Image.new("L", (100, 100), 128).save(tmp_path / "photos" / "flat.png")
    url = f"{settings.media_url}/photos/"
    assert photo_hash(url + "a.png") and photo_hash(url + "flat.png") is None

    user, _ = make_user()
    ids = [make_listing(user)["id"] for _ in range(2)]
    with SessionLocal() as db:
        for listing, name in zip(db.scalars(select(Listing).order_by(Listing.id)), ("a.png", "b.jpg")):
            listing.photo_hashes = [photo_hash(url + name)]
        db.commit()
        assert [(p["why"], [x.id for x in p["listings"]]) for p in find_duplicates(db)] == [(["photo"], ids)]


def test_seller_type_is_filterable(client, make_user, make_listing):
    user, _ = make_user()
    owner = make_listing(user, attrs=FLAT | {"seller_type": "Собственник"})["id"]
    make_listing(user, attrs=FLAT | {"seller_type": "Маклер"})
    r = client.get("/listings", params={"category": "realty", "seller_type": "Собственник"})
    assert [x["id"] for x in r.json()] == [owner]


def test_duplicates_are_admin_only(client, make_user):
    user, _ = make_user()
    assert client.get("/admin/duplicates", headers=user).status_code == 403
