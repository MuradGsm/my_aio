from langchain_core.messages import HumanMessage

from app.agent import graph
from app.agent.tools import TOOLS
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Listing
from app.services import embedding_service


def ids(client, **params):
    r = client.get("/listings", params={"category": "realty", **params})
    assert r.status_code == 200, r.text
    return [x["id"] for x in r.json()]


def test_filters_narrow_results(client, make_user, make_listing):
    user, _ = make_user()
    two = make_listing(user)["id"]
    three = make_listing(user, price=1200, attrs={"prop_type": "Квартира", "deal": "Аренда", "rooms": 3, "area": 90})["id"]
    assert set(ids(client)) == {two, three}
    assert ids(client, rooms_min=3) == [three]
    assert ids(client, price_max=900) == [two]
    assert ids(client, city="Гянджа") == []
    assert client.get("/listings", params={"category": "realty", "bad": 1}).status_code == 422


def test_cache_is_reset_after_change(client, make_user, make_listing):
    user, _ = make_user()
    item = make_listing(user)["id"]
    assert ids(client) == [item]
    client.patch(f"/listings/{item}", json={"status": "hidden"}, headers=user)
    assert ids(client) == []


def test_agent_search_tool(make_user, make_listing):
    user, _ = make_user()
    make_listing(user)
    tool = next(t for t in TOOLS if t.name == "search_realty")
    msg = tool.invoke({"name": tool.name, "args": {"deal": "Аренда"}, "id": "1", "type": "tool_call"})
    assert "1" in msg.content
    assert msg.artifact["type"] == "catalog"
    assert msg.artifact["filters"]["deal"] == "Аренда"


def test_agent_forces_search_tool(monkeypatch):
    """Модель подменена: проверяем только, что в режиме поиска вызов инструмента обязателен."""
    seen = {}

    class Fake:
        def bind_tools(self, tools, tool_choice=None):
            seen["choice"] = tool_choice
            return self

        def invoke(self, messages):
            return "ok"

    monkeypatch.setattr(graph, "base_llm", Fake())
    graph._invoke_agent("search", "realty", [HumanMessage("kirayə mənzil")])
    assert seen["choice"] == "search_realty"


def test_semantic_search_orders_by_meaning(client, make_user, make_listing, monkeypatch):
    """Векторы заданы вручную: проверяется pgvector и порог, а не качество bge-m3."""
    user, _ = make_user()
    near = make_listing(user, title="Первая")["id"]
    far = make_listing(user, title="Вторая")["id"]
    x = [1.0] + [0.0] * 1023
    y = [0.0, 1.0] + [0.0] * 1022
    with SessionLocal() as db:
        db.get(Listing, near).embedding = x
        db.get(Listing, far).embedding = y
        db.commit()
    monkeypatch.setattr(settings, "semantic_search", True)
    monkeypatch.setattr(embedding_service, "embed_query", lambda q: x)
    assert ids(client, q="запрос") == [near]
