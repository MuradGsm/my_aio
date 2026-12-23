CAR = {"make": "мерседес", "model": "E220", "year": 2018, "km": 100_000}


def _post(client, headers, **attrs):
    body = {"category": "cars", "city": "Баку", "price": 30_000, "attrs": CAR | attrs}
    return client.post("/listings", json=body, headers=headers)


def test_make_is_normalized_and_searchable(client, make_user):
    user, _ = make_user()
    r = _post(client, user)
    assert r.status_code == 201, r.text
    assert r.json()["attrs"]["make"] == "Mercedes"
    found = client.get("/listings", params={"category": "cars", "make": "Mercedes-Benz"}).json()
    assert [x["id"] for x in found] == [r.json()["id"]]


def test_vin_is_checked(client, make_user):
    user, _ = make_user()
    assert _post(client, user, vin="123").status_code == 422
    assert _post(client, user, vin="jtnb11hk0j3000001").json()["attrs"]["vin"] == "JTNB11HK0J3000001"
