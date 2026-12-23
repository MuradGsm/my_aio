ATTRS = {"service_type": "Ремонт и строительство", "name": "Электрик"}
POINT = {"metro": "Гянджлик", "lat": 40.4, "lon": 49.85, "landmark": "у парка"}


def _create(make_listing, headers, provider):
    return make_listing(headers, category="services", price=20, title="Электрик",
                        attrs=ATTRS | {"provider_type": provider}, **POINT)


def test_private_master_keeps_only_metro(make_user, make_listing):
    user, _ = make_user()
    item = _create(make_listing, user, "Частный мастер")
    assert item["metro"] and (item["lat"], item["lon"], item["landmark"]) == (None, None, None)


def test_company_keeps_point(make_user, make_listing):
    user, _ = make_user()
    item = _create(make_listing, user, "Компания / бригада")
    assert (item["lat"], item["lon"], item["landmark"]) == (40.4, 49.85, "у парка")
