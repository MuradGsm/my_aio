import pytest

from app.agent.tools import TOOLS
from app.core.locations import normalize_metro, normalize_settlement

FLAT = {"prop_type": "Квартира", "deal": "Аренда", "rooms": 2, "area": 60}


@pytest.mark.parametrize("text", ["Elmlər m.", "elmler", "м. Элмляр", "Elmlər Akademiyası metrosu"])
def test_metro_spellings(text):
    assert normalize_metro(text) == "Элмляр Академиясы"


def test_settlement_spellings():
    assert normalize_settlement("Bakıxanov qəs.") == normalize_settlement("пос. Бакиханов") == "Бакиханов"


def test_location_is_saved_and_filtered(client, make_user, make_listing):
    user, _ = make_user()
    item = make_listing(user, metro="Gənclik", landmark="рядом с Atatürk parkı", lat=40.4, lon=49.85)
    make_listing(user)
    assert item["metro"] == "Гянджлик"
    for params in ({"metro": "Гянджлик"}, {"q": "atatürk"}):
        r = client.get("/listings", params={"category": "realty", **params})
        assert [x["id"] for x in r.json()] == [item["id"]], params
    assert client.get("/listings", params={"category": "realty", "metro": "нет такой"}).status_code == 422


def test_location_rules(client, make_user, make_listing):
    user, _ = make_user()
    body = {"category": "realty", "city": "Гянджа", "price": 500, "attrs": FLAT}
    assert client.post("/listings", json=body | {"metro": "Sahil"}, headers=user).status_code == 422
    assert client.post("/listings", json=body | {"lat": 40.4}, headers=user).status_code == 422
    url = f"/listings/{make_listing(user, metro='Sahil', landmark='у моря')['id']}"
    assert client.patch(url, json={"price": 900}, headers=user).json()["metro"] == "Сахил"
    moved = client.patch(url, json={"city": "Гянджа"}, headers=user).json()
    assert (moved["metro"], moved["landmark"]) == (None, "у моря")
    assert client.patch(url, json={"landmark": ""}, headers=user).json()["landmark"] is None


def test_agent_understands_metro(make_user, make_listing):
    user, _ = make_user()
    make_listing(user, metro="Gənclik")
    tool = next(t for t in TOOLS if t.name == "search_realty")
    msg = tool.invoke({"name": tool.name, "args": {"metro": "Гянджлик"}, "id": "1", "type": "tool_call"})
    assert msg.artifact["filters"]["metro"] == "Гянджлик"
    assert "1" in msg.content


def test_map_point_can_be_removed(client, make_user, make_listing):
    user, _ = make_user()
    url = f"/listings/{make_listing(user, lat=40.4, lon=49.85)['id']}"
    assert client.patch(url, json={"price": 900}, headers=user).json()["lat"] == 40.4
    assert client.patch(url, json={"lat": None, "lon": None}, headers=user).json()["lat"] is None
    assert client.get("/listings/locations").json()["map"]["url"].startswith("https://")
