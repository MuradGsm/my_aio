import pytest

from app.agent.tools import TOOLS
from app.core.locations import METRO_NAMES, neighbors
from app.core.wishes import matched

SEARCH = next(t for t in TOOLS if t.name == "search_realty")


def run(**args):
    return SEARCH.invoke({"name": SEARCH.name, "args": args, "id": "1", "type": "tool_call"})


@pytest.mark.parametrize("wish, text, found", [
    ("тихо", "Тихий двор", True), ("тихо", "не очень тихо", False), ("школа", "рядом школа и сад", True),
    ("школа", "школы рядом нет", False), ("школа", "Məktəbə yaxın", True), ("парк", "есть парковка", False),
    ("парк", "рядом с парком", True), ("для семьи", "семь комнат", False), ("тихо", "sakit deyil", False),
])
def test_wish_matching(wish, text, found):
    assert matched([wish], text) == ([wish] if found else [])


def test_wishes_rank_but_do_not_filter(client, make_user, make_listing):
    user, _ = make_user()
    good = make_listing(user, description="Тихий двор, рядом школа")["id"]
    half = make_listing(user, description="Тихо")["id"]
    bad = make_listing(user, description="Школы рядом нет")["id"]
    r = client.get("/listings", params={"category": "realty", "wishes": "тихо,школа"}).json()
    assert [x["id"] for x in r] == [good, half, bad]
    assert [x["matched"] for x in r] == [["тихо", "школа"], ["тихо"], []]
    msg = run(wishes=["тихо"])
    assert "Найдено объявлений: 3" in msg.content and "упомянуты в тексте 2" in msg.content
    assert client.get("/listings", params={"wishes": "космос"}).status_code == 422


def test_empty_search_suggests_real_options(make_user, make_listing):
    user, _ = make_user()
    make_listing(user, price=600, metro="Низами")
    msg = run(metro="Элмляр Академиясы", price_max=500, wishes=["тихо"])
    assert "Ничего не найдено" in msg.content
    options = msg.artifact.get("suggestions", [])
    assert all(o["n"] >= 1 and o["filters"]["wishes"] == "тихо" for o in options)
    assert not options  # нужны сразу две уступки: такие варианты не выдумываем
    options = run(metro="Элмляр Академиясы", price_max=700).artifact["suggestions"]
    assert [(o["label"], o["n"]) for o in options] == [("метро Низами", 1), ("любое метро", 1)]


def test_neighbors_are_known_stations():
    assert all(n in METRO_NAMES for s in METRO_NAMES for n in neighbors(s))
    assert neighbors("Гянджлик") == ["28 Мая", "Нариман Нариманов"]
