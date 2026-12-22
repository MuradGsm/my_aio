from app.agent.tools import _normalize_pricing, _normalize_search_values
from app.services.embedding_service import _shrink


def test_blank_arguments_are_removed():
    assert _normalize_search_values({"city": " Баку ", "q": "  ", "x": None, "y": []}) == {"city": "Баку"}


def test_negotiable_drops_price():
    data = {"price": 100, "price_type": "negotiable"}
    assert _normalize_pricing(data, ["fixed", "negotiable"]) == "negotiable"
    assert "price" not in data


def test_price_means_fixed():
    data = {"price": 100}
    assert _normalize_pricing(data, ["fixed", "negotiable"]) == "fixed"


def test_shrink_normalizes_vector():
    assert _shrink([3.0, 4.0, 5.0], 2) == [0.6, 0.8]
