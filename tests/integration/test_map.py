from app.agent.tools import TOOLS
from scripts.import_complexes import load, save

BOX = "40.39,49.84,40.41,49.86"


def add_complex(client, admin, name="ТЕСТ Комплекс", **over):
    r = client.post("/admin/complexes", json={"name": name, "city": "Баку", "lat": 40.4, "lon": 49.85} | over,
                    headers=admin)
    assert r.status_code == 201, r.text
    return r.json()


def ids(client, **params):
    r = client.get("/listings", params={"category": "realty", **params})
    assert r.status_code == 200, r.text
    return sorted(x["id"] for x in r.json())


def test_points_and_area_search(client, make_user, make_listing):
    user, _ = make_user()
    inside = make_listing(user, lat=40.4, lon=49.85)
    outside = make_listing(user, lat=40.6, lon=49.85)
    make_listing(user)  # без точки
    data = client.get("/listings/points", params={"category": "realty"}).json()
    assert data["total"] == 3
    assert [p["id"] for p in data["points"]] == [outside["id"], inside["id"]]
    assert ids(client, bbox=BOX) == [inside["id"]]
    assert client.get("/listings/points", params={"category": "realty", "bbox": BOX}).json()["total"] == 1
    for bad in ("1,2,3", "nan,49,41,50", "40.5,49,40.4,50", "a,b,c,d"):
        assert client.get("/listings", params={"category": "realty", "bbox": bad}).status_code == 422, bad


def test_complex_directory(client, make_user, make_listing):
    user, _ = make_user()
    admin, _ = make_user("admin", admin=True)
    assert client.post("/admin/complexes", json={"name": "Чужой", "city": "Баку"}, headers=user).status_code == 403
    item = add_complex(client, admin)
    assert client.post("/admin/complexes", json={"name": "тест комплекс", "city": "Баку"}, headers=admin).status_code == 409
    assert client.get("/listings/locations").json()["complexes"][0]["name"] == "ТЕСТ Комплекс"

    flat = make_listing(user, complex_id=item["id"])
    make_listing(user)
    assert flat["complex"]["name"] == "ТЕСТ Комплекс"
    assert ids(client, complex="тест комплекс") == [flat["id"]]
    assert ids(client, bbox=BOX) == [flat["id"]]  # своей точки нет, берётся точка комплекса
    assert client.get("/listings/points", params={"category": "realty"}).json()["points"][0]["lat"] == 40.4

    body = {"category": "realty", "city": "Гянджа", "price": 500, "complex_id": item["id"],
            "attrs": {"prop_type": "Квартира", "deal": "Аренда", "rooms": 2, "area": 60}}
    assert client.post("/listings", json=body, headers=user).status_code == 422
    assert client.post("/listings", json=body | {"complex_id": 999}, headers=user).status_code == 422
    moved = client.patch(f"/listings/{flat['id']}", json={"city": "Гянджа"}, headers=user).json()
    assert moved["complex"] is None

    client.patch(f"/listings/{flat['id']}", json={"city": "Баку", "complex_id": item["id"]}, headers=user)
    assert client.delete(f"/admin/complexes/{item['id']}", headers=admin).status_code == 204
    assert client.get(f"/listings/{flat['id']}").json()["complex"] is None


def test_import_csv(tmp_path):
    f = tmp_path / "c.csv"
    f.write_text("﻿name,city,metro,lat,lon\nТЕСТ А,Bakı,Gənclik,40.4,49.85\nтест а,Баку,,,\n", encoding="utf-8")
    rows, errors = load(str(f))
    assert not errors and rows[0].metro == "Гянджлик"
    assert save(rows) == (1, 1)
    f.write_text("name,city,lat\nТЕСТ Б,Баку,40.4\n", encoding="utf-8")
    assert load(str(f))[1]


def test_agent_searches_by_complex(client, make_user, make_listing):
    user, _ = make_user()
    admin, _ = make_user("admin", admin=True)
    make_listing(user, complex_id=add_complex(client, admin)["id"])
    tool = next(t for t in TOOLS if t.name == "search_realty")
    msg = tool.invoke({"name": tool.name, "args": {"complex": "ТЕСТ Комплекс"}, "id": "1", "type": "tool_call"})
    assert msg.artifact["filters"]["complex"] == "ТЕСТ Комплекс"
    assert "1" in msg.content
