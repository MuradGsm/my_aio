from app.core.config import settings
from app.core.db import SessionLocal
from app.models import User
from scripts.import_listings import run


def test_import_checks_first_then_loads_and_skips_repeats(client, make_user, tmp_path):
    _, user_id = make_user("agency")
    with SessionLocal() as db:
        email = db.get(User, user_id).email
    path = tmp_path / "jobs.csv"
    path.write_text("title;price;city;offer_type;position;job_category;employment\n"
                    "Курьер;700;Баку;Вакансия;Курьер;Другое;Полный день\n"
                    "Плохая;500;Баку;Вакансия;Плохая;Нет такой;Полный день\n", encoding="utf-8")
    with SessionLocal() as db:
        done, errors = run(db, path, "jobs", email, apply=False)
        assert (done, len(errors)) == (1, 1) and client.get("/listings").json() == []
        assert run(db, path, "jobs", email, apply=True)[0] == 1
        assert run(db, path, "jobs", email, apply=True)[0] == 0
    assert [x["title"] for x in client.get("/listings").json()] == ["Курьер"]


def test_hidden_sections_leave_the_menu(client, monkeypatch):
    monkeypatch.setattr(settings, "enabled_sections", "realty,cars")
    assert {c["slug"] for c in client.get("/categories").json()} == {"realty", "cars"}
