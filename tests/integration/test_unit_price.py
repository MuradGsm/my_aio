def test_sort_by_unit_price(client, make_user, make_listing):
    user, _ = make_user()

    def add(price, **attrs):
        return make_listing(user, price=price, attrs={"prop_type": "Квартира", "deal": "Продажа", "rooms": 2} | attrs)["id"]

    big = add(100_000, area=100)  # 1000 за м²
    small = add(80_000, area=40)  # 2000 за м²
    land = make_listing(user, price=30_000, attrs={"prop_type": "Участок", "deal": "Продажа", "sot": 6})["id"]  # 5000
    daily = add(90, area=60, deal="Посуточно")

    def ids(sort):
        r = client.get("/listings", params={"category": "realty", "sort": sort})
        assert r.status_code == 200, r.text
        return [x["id"] for x in r.json()]

    assert ids("unit_price_asc") == [big, small, land, daily]
    assert ids("unit_price_desc") == [land, small, big, daily]
    assert client.get("/listings", params={"category": "cars", "sort": "unit_price_asc"}).status_code == 422
