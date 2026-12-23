from app.core.db import SessionLocal
from app.services.price_service import PriceService


def _estimate(category, **filters):
    city = filters.pop("city", "Баку")
    with SessionLocal() as db:
        return PriceService(db).estimate(category, city=city, filters=filters)


def _car(make_listing, headers, price, year, city="Баку", model="Camry"):
    make_listing(headers, category="cars", city=city, price=price, title=f"Toyota {model} {year}",
                 attrs={"make": "Toyota", "model": model, "year": year, "km": 100_000})


def _service(make_listing, headers, price, unit):
    make_listing(headers, category="services", price=price, title="Электрик",
                 attrs={"service_type": "Ремонт и строительство", "name": "Электрик", "price_unit": unit})


CAMRY = {"make": "Toyota", "model": "Camry", "year_min": 2018, "year_max": 2018}


def test_car_needs_make_model_year():
    assert _estimate("cars", make="Toyota").missing == ["Модель", "Год"]


def test_car_year_window(make_user, make_listing):
    headers, _ = make_user()
    for year in (2016, 2017, 2018, 2019, 2020):
        _car(make_listing, headers, 30_000, year)
    for _ in range(5):
        _car(make_listing, headers, 8_000, 2008)
    est = _estimate("cars", **CAMRY)
    assert (est.n, est.median, est.scope) == (5, 30_000, "exact")


def test_car_old_years_never_mixed_in(make_user, make_listing):
    headers, _ = make_user()
    for _ in range(10):
        _car(make_listing, headers, 8_000, 2008)
    assert _estimate("cars", **CAMRY).scope == "none"


def test_car_widens_city(make_user, make_listing):
    headers, _ = make_user()
    for _ in range(5):
        _car(make_listing, headers, 30_000, 2018, city="Гянджа")
    assert _estimate("cars", **CAMRY).scope == "any_city"


def test_service_needs_unit():
    est = _estimate("services", service_type="Ремонт и строительство")
    assert est.missing == ["Цена указана"]


def test_service_units_not_mixed(make_user, make_listing):
    headers, _ = make_user()
    for _ in range(5):
        _service(make_listing, headers, 20, "За час")
        _service(make_listing, headers, 500, "За услугу")
    est = _estimate("services", service_type="Ремонт и строительство", price_unit="За час")
    assert (est.n, est.median) == (5, 20)
