import pytest

from app.core.professions import split_query


@pytest.mark.parametrize("typed, other", [
    ("репетитор", "repetitor"), ("evakuator", "эвакуатор"), ("manikur", "маникюр"),
    ("ремонт", "təmir"), ("temizlik", "уборк"), ("грузоперевозки", "yük daşıma"),
])
def test_service_words_work_in_both_languages(typed, other):
    assert other in split_query(typed)[0]
