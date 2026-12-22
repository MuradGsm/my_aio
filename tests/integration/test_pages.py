from app.core.config import settings


def test_listing_page(client, make_user, make_listing, monkeypatch):
    monkeypatch.setattr(settings, "public_url", "https://example.az")
    user, _ = make_user()
    evil = '</script><script>alert(1)</script>'
    item = make_listing(user, title=f"Квартира {evil}"[:150], description=evil)["id"]
    r = client.get(f"/listing/{item}")
    assert r.status_code == 200
    assert f'<link rel="canonical" href="https://example.az/listing/{item}">' in r.text
    assert "<script>alert" not in r.text
    assert "+994501234567" not in r.text
    assert f"https://example.az/listing/{item}</loc>" in client.get("/sitemap.xml").text
    assert "Sitemap: https://example.az/sitemap.xml" in client.get("/robots.txt").text


def test_hidden_listing_is_not_indexed(client, make_user, make_listing):
    user, _ = make_user()
    item = make_listing(user)["id"]
    client.patch(f"/listings/{item}", json={"status": "hidden"}, headers=user)
    r = client.get(f"/listing/{item}")
    assert r.status_code == 404 and "noindex" in r.text and "Квартира в Ясамале" not in r.text
    assert f"/listing/{item}<" not in client.get("/sitemap.xml").text
