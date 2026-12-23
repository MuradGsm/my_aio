from app.core.config import settings
from app.core.phones import normalize_phone
from app.services.auth_service import hash_password, verify_password


def _register(client, i, **over):
    body = {"email": f"s{i}@example.com", "password": "secret123", "name": "x", "phone": "050 123 45 67"} | over
    return client.post("/auth/register", json=body)


def test_phone_is_checked_and_normalized(client):
    for bad in ("abcde", "12345", "+7 900 123 45 67", "501234567890"):
        assert _register(client, 0, phone=bad).status_code == 422, bad
    assert _register(client, 1).json()["user"]["phone"] == "+994501234567"
    assert normalize_phone("+994 (50) 123-45-67") == normalize_phone("994501234567") == "+994501234567"


def test_short_password_rejected(client):
    assert _register(client, 0, password="1234567").status_code == 422


def test_registration_is_limited(client):
    codes = [_register(client, i).status_code for i in range(settings.register_per_hour + 1)]
    assert codes == [201] * settings.register_per_hour + [429]


def test_listing_and_upload_are_limited(client, make_user, make_listing, monkeypatch):
    monkeypatch.setattr(settings, "listings_per_hour", 1)
    monkeypatch.setattr(settings, "upload_photos_per_hour", 1)
    headers, _ = make_user()
    make_listing(headers)
    assert client.post("/listings", json={"category": "realty", "city": "Баку", "price": 1}, headers=headers).status_code == 429
    files = [("files", ("a.jpg", b"x", "image/jpeg"))] * 2
    assert client.post("/upload/photos", files=files, headers=headers).status_code == 429


def test_old_password_hash_still_works():
    import hashlib
    salt = b"0" * 16
    old = f"{salt.hex()}${hashlib.pbkdf2_hmac('sha256', b'secret', salt, 120_000).hex()}"
    assert verify_password("secret", old) and not verify_password("other", old)
    assert verify_password("secret123", hash_password("secret123"))


def test_headers_and_docs(client):
    r = client.get("/")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404
