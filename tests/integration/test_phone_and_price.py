from app.core.db import SessionLocal
from app.services.price_service import PriceService


def test_guest_phone_limit(client, make_user, make_listing):
    seller, _ = make_user("seller")
    buyer, _ = make_user("buyer")
    url = f"/listings/{make_listing(seller)['id']}/phone"
    assert [client.get(url).status_code for _ in range(11)] == [200] * 10 + [429]
    assert client.get(url, headers=buyer).status_code == 200  # вошедший считается отдельно


def estimate(**filters):
    with SessionLocal() as db:
        return PriceService(db).estimate("realty", city="Баку", filters=filters)


def flat(make_listing, headers, rooms, area, price, deal="Продажа"):
    make_listing(headers, price=price, attrs={"prop_type": "Квартира", "deal": deal, "rooms": rooms, "area": area})


def test_estimate_requires_deal_and_type(make_listing):
    est = estimate(rooms_min=1)
    assert est.scope == "none" and len(est.missing) == 2
    assert est.to_artifact() is None


def test_estimate_does_not_mix_rooms_or_deals(make_user, make_listing):
    user, _ = make_user()
    for _ in range(5):
        flat(make_listing, user, rooms=3, area=90, price=180_000)
        flat(make_listing, user, rooms=1, area=40, price=500, deal="Аренда")
    flat(make_listing, user, rooms=1, area=40, price=80_000)
    est = estimate(deal="Продажа", prop_type="Квартира", rooms_min=1, rooms_max=1)
    assert (est.scope, est.n, est.median) == ("none", 1, None)


def test_estimate_price_per_square_meter(make_user, make_listing):
    user, _ = make_user()
    for area in (55, 58, 60, 62, 65):
        flat(make_listing, user, rooms=2, area=area, price=area * 2000)
    est = estimate(deal="Продажа", prop_type="Квартира", area_min=60, area_max=60)
    assert (est.scope, est.n, est.unit, est.unit_median) == ("exact", 5, "м²", 2000)
