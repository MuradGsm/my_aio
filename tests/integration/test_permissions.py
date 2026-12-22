from uuid import uuid4

from app.core.db import SessionLocal
from app.services import chat_service


def test_stranger_cannot_change_listing(client, make_user, make_listing):
    owner, _ = make_user("owner")
    stranger, _ = make_user("stranger")
    url = f"/listings/{make_listing(owner)['id']}"
    assert client.patch(url, json={"price": 1}, headers=stranger).status_code == 403
    assert client.delete(url, headers=stranger).status_code == 403
    assert client.get(url).json()["price"] == "800.00"
    assert client.delete(url, headers=owner).status_code == 204
    assert client.get(url).status_code == 404


def test_admin_only(client, make_user, make_listing):
    user, _ = make_user("user")
    admin, _ = make_user("boss", admin=True)
    item = make_listing(user)["id"]
    assert client.get("/admin/overview", headers=user).status_code == 403
    assert client.post(f"/admin/listings/{item}/block", headers=admin).status_code == 204
    assert client.get(f"/listings/{item}").status_code == 404
    assert client.patch(f"/listings/{item}", json={"status": "active"}, headers=user).status_code == 403


def test_banned_user_loses_access(client, make_user, make_listing):
    user, uid = make_user("user")
    admin, _ = make_user("boss", admin=True)
    item = make_listing(user)["id"]
    assert client.post(f"/admin/users/{uid}/ban", headers=admin).status_code == 204
    assert client.get("/auth/me", headers=user).status_code == 401
    assert client.get(f"/listings/{item}").status_code == 404


def test_foreign_ai_chat_is_private(client, make_user):
    _, owner_id = make_user("owner")
    stranger, _ = make_user("stranger")
    chat_id = uuid4()
    with SessionLocal() as db:
        chat_service.save_turn(db, chat_id, owner_id, "секрет", "ответ", [])
    assert client.get(f"/chats/{chat_id}", headers=stranger).status_code == 404
    assert client.delete(f"/chats/{chat_id}", headers=stranger).status_code == 404
    r = client.post("/chat", json={"message": "привет", "session_id": str(chat_id)}, headers=stranger)
    assert r.status_code == 403


def test_messages_are_private(client, make_user, make_listing):
    seller, _ = make_user("seller")
    buyer, _ = make_user("buyer")
    stranger, _ = make_user("stranger")
    item = make_listing(seller)["id"]
    r = client.post("/conversations", json={"listing_id": item, "body": "Salam"}, headers=buyer)
    assert r.status_code == 201
    url = f"/conversations/{r.json()['conversation_id']}"
    assert client.get("/conversations/unread", headers=seller).json() == {"count": 1}
    assert client.get(url, headers=stranger).status_code == 404
    assert client.post(f"{url}/messages", json={"body": "hi"}, headers=stranger).status_code == 404
    assert client.get(url, headers=seller).status_code == 200
    assert client.get("/conversations/unread", headers=seller).json() == {"count": 0}
