from app.core.db import SessionLocal
from app.services.trust_service import find_duplicates

CAR = {"make": "Toyota", "model": "Camry", "year": 2018, "km": 100_000}
TEXT = "Машина в хорошем состоянии, один хозяин, обслуживалась вовремя"


def _car(make_listing, headers, price=30_000, description="", city="Баку", **attrs):
    return make_listing(headers, category="cars", city=city, price=price, title="Toyota Camry",
                        description=description, attrs=CAR | attrs)["id"]


def test_low_price_warning_for_cars(client, make_user, make_listing):
    user, _ = make_user()
    cheap = _car(make_listing, user, price=15_000)
    damaged = _car(make_listing, user, price=15_000, damaged=True)
    for year in (2016, 2017, 2019, 2020):
        _car(make_listing, user, city="Гянджа", year=year)
    assert client.get(f"/listings/{cheap}/price-check").json() == {"low": True, "percent": 50, "n": 6}
    assert client.get(f"/listings/{damaged}/price-check").json() == {"low": False}


def test_different_cars_are_not_duplicates(make_user, make_listing):
    user, _ = make_user()
    _car(make_listing, user, description=TEXT)
    _car(make_listing, user, description=TEXT, km=150_000)
    with SessionLocal() as db:
        assert find_duplicates(db, "cars") == []


def test_car_duplicates_by_text_and_vin(make_user, make_listing):
    user, _ = make_user()
    text = [_car(make_listing, user, description=TEXT), _car(make_listing, user, description=TEXT, make="toyota")]
    vin = [_car(make_listing, user, km=1, vin="JTNB11HK0J3000001"),
           _car(make_listing, user, km=2, price=50_000, vin="jtnb11hk0j3000001")]
    with SessionLocal() as db:
        found = {(tuple(p["why"]), tuple(x.id for x in p["listings"])) for p in find_duplicates(db, "cars")}
    assert found == {(("text",), tuple(text)), (("vin",), tuple(vin))}
