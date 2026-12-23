from datetime import datetime, timedelta, timezone

from app.core.db import SessionLocal
from app.models import Listing, Subscription
from app.services.subscription_service import SubscriptionService


def vacancy(make_listing, headers, title, price=700, offer="Вакансия"):
    return make_listing(headers, category="jobs", title=title, price=price,
                        attrs={"offer_type": offer, "position": title, "job_category": "Другое",
                               "employment": "Полный день"})


def run(method):
    with SessionLocal() as db:
        return getattr(SubscriptionService(db), method)()


def test_digest_sends_only_new_matching_vacancies_once(client, make_user, make_listing, caplog):
    boss, _ = make_user("boss")
    seeker, _ = make_user("seeker")
    vacancy(make_listing, boss, "Курьер старый")
    body = {"q": "курьер", "price_min": "600"}
    assert client.post("/subscriptions", json=body).status_code == 401
    assert client.post("/subscriptions", json={"nonsense": "1"}, headers=seeker).status_code == 422
    first = client.post("/subscriptions", json=body, headers=seeker).json()
    assert client.post("/subscriptions", json=body, headers=seeker).json()["id"] == first["id"]
    vacancy(make_listing, boss, "Kuryer новый")
    vacancy(make_listing, boss, "Курьер дешёвый", 300)
    vacancy(make_listing, boss, "Курьер ищет работу", offer="Резюме")
    with caplog.at_level("INFO", logger="uvicorn.error"):
        assert run("send_digests") == 1
    assert "Kuryer новый" in caplog.text and "/subscriptions/unsubscribe?token=" in caplog.text
    for title in ("Курьер старый", "Курьер дешёвый", "Курьер ищет работу"):
        assert title not in caplog.text
    assert run("send_digests") == 0


def test_unsubscribe_link_needs_button_press(client, make_user):
    seeker, _ = make_user("seeker")
    client.post("/subscriptions", json={}, headers=seeker)
    with SessionLocal() as db:
        token = db.query(Subscription).one().token
    url = f"/subscriptions/unsubscribe?token={token}"
    assert client.get(url).status_code == 200
    assert len(client.get("/subscriptions", headers=seeker).json()) == 1
    assert client.post(url).status_code == 200
    assert client.get("/subscriptions", headers=seeker).json() == []


def test_reminder_once_and_again_after_renew(client, make_user, make_listing):
    boss, _ = make_user("boss")
    item = vacancy(make_listing, boss, "Курьер")

    def soon():
        with SessionLocal() as db:
            db.get(Listing, item["id"]).expires_at = datetime.now(timezone.utc) + timedelta(days=2)
            db.commit()

    assert run("send_reminders") == 0
    soon()
    assert run("send_reminders") == 1
    assert run("send_reminders") == 0
    client.post(f"/listings/{item['id']}/renew", headers=boss)
    soon()
    assert run("send_reminders") == 1
