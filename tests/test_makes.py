import pytest

from app.core.makes import MAKES, normalize_make


@pytest.mark.parametrize("typed", ["Mercedes-Benz", "  mercedes   benz ", "мерседес", "MERCEDES"])
def test_one_make_one_spelling(typed):
    assert normalize_make(typed) == "Mercedes"


def test_unknown_make_is_kept():
    assert normalize_make(" Zeekr ") == "Zeekr"


def test_aliases_are_unique():
    names = [a for name, other in MAKES.items() for a in (name.lower(), *other)]
    assert len(names) == len(set(names))
