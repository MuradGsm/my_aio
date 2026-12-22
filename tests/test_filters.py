import pytest

from app.categories import CATEGORIES
from app.services.listing_service import InvalidFilters, is_active, parse_filters

REALTY = CATEGORIES["realty"]["fields"]


def test_range_filters():
    out = parse_filters(REALTY, {"rooms_min": "2", "rooms_max": "3"})
    assert ("rooms", "min", 2) in out
    assert ("rooms", "max", 3) in out


def test_empty_values_are_skipped():
    assert parse_filters(REALTY, {"rooms_min": "", "deal": None}) == []


@pytest.mark.parametrize("raw", [
    {"unknown": "1"},
    {"rooms_min": "много"},
    {"rooms_min": "4", "rooms_max": "2"},
])
def test_bad_filters_are_rejected(raw):
    with pytest.raises(InvalidFilters):
        parse_filters(REALTY, raw)


def test_conditional_field():
    rooms = next(f for f in REALTY if f["key"] == "rooms")
    assert is_active(rooms, {"prop_type": "Квартира"})
    assert not is_active(rooms, {"prop_type": "Гараж"})
