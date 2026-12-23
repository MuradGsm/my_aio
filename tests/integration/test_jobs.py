from datetime import datetime, timedelta, timezone

from app.core.db import SessionLocal
from app.models import Listing


def job(make_listing, headers, title, price=None, offer="Вакансия", **attrs):
    over = {"category": "jobs", "title": title, "price": price,
            "price_type": "fixed" if price else "negotiable",
            "attrs": {"offer_type": offer, "position": title, "job_category": "Другое",
                      "employment": "Полный день"} | attrs}
    return make_listing(headers, **over)


def titles(client, **params):
    r = client.get("/listings", params={"category": "jobs"} | params)
    assert r.status_code == 200, r.text
    return {x["title"] for x in r.json()}


def test_salary_filter_uses_whole_range(client, make_user, make_listing):
    h, _ = make_user()
    job(make_listing, h, "Вилка", 600, salary_to=1000)
    job(make_listing, h, "Ровно", 700)
    job(make_listing, h, "Договорная")
    assert titles(client, price_min=800) == {"Вилка"}
    assert titles(client, price_min=650) == {"Вилка", "Ровно"}
    assert titles(client, price_max=650) == {"Вилка"}
    assert titles(client, price_min=1100) == set()
    assert client.get("/listings/points", params={"category": "jobs", "price_min": 800}).json()["total"] == 1


def test_no_experience_vacancy_suits_everyone_but_resume_does_not(client, make_user, make_listing):
    h, _ = make_user()
    job(make_listing, h, "Всем", 500, experience="Без опыта")
    job(make_listing, h, "Опытным", 900, experience="1–3 года")
    job(make_listing, h, "Новичок", 500, offer="Резюме", experience="Без опыта")
    job(make_listing, h, "Мастер", 900, offer="Резюме", experience="1–3 года")
    assert titles(client, offer_type="Вакансия", experience="1–3 года") == {"Всем", "Опытным"}
    assert titles(client, offer_type="Вакансия", experience="Без опыта") == {"Всем"}
    assert titles(client, offer_type="Резюме", experience="1–3 года") == {"Мастер"}


def test_old_gender_and_age_are_hidden_and_do_not_block_editing(client, make_user, make_listing):
    h, _ = make_user()
    item = job(make_listing, h, "Охранник", 650)
    with SessionLocal() as db:
        row = db.get(Listing, item["id"])
        row.attrs = {**row.attrs, "gender": "Мужской", "age_from": 21, "age_to": 45}
        db.commit()
    assert not {"gender", "age_from", "age_to"} & set(client.get(f"/listings/{item['id']}").json()["attrs"])
    r = client.patch(f"/listings/{item['id']}", json={"attrs": {"salary_to": 800}}, headers=h)
    assert r.status_code == 200, r.text
    assert client.get("/listings", params={"category": "jobs", "gender": "Мужской"}).status_code == 422


def test_resume_age_from_15(client, make_user, make_listing):
    h, _ = make_user()
    body = {"category": "jobs", "city": "Баку", "price_type": "negotiable",
            "attrs": {"offer_type": "Резюме", "position": "Курьер", "job_category": "Другое",
                      "employment": "Полный день", "age": 14}}
    assert client.post("/listings", json=body, headers=h).status_code == 422
    body["attrs"]["age"] = 15
    assert client.post("/listings", json=body, headers=h).status_code == 201


def test_agent_search_never_mixes_vacancies_and_resumes(make_user, make_listing):
    from app.agent.tools import TOOLS

    h, _ = make_user()
    job(make_listing, h, "Вакансия бухгалтера", 900)
    job(make_listing, h, "Резюме бухгалтера", 900, offer="Резюме")
    tool = next(t for t in TOOLS if t.name == "search_jobs")
    msg = tool.invoke({"type": "tool_call", "id": "1", "name": "search_jobs", "args": {}})
    assert "Найдено объявлений: 1." in msg.content
    assert msg.artifact["filters"]["offer_type"] == "Вакансия"


def test_vacancy_has_metro_and_point_resume_has_no_point(client, make_user, make_listing):
    h, _ = make_user()
    place = {"metro": "Нариман Нариманов", "lat": 40.40, "lon": 49.87, "landmark": "у парка"}

    def create(title, offer):
        return make_listing(h, category="jobs", title=title, price=700, **place,
                            attrs={"offer_type": offer, "position": title, "job_category": "Другое",
                                   "employment": "Полный день"})

    vacancy, resume = create("Вакансия", "Вакансия"), create("Резюме", "Резюме")
    assert (vacancy["metro"], vacancy["lat"], vacancy["landmark"]) == ("Нариман Нариманов", 40.40, "у парка")
    assert resume["metro"] == "Нариман Нариманов"
    assert (resume["lat"], resume["lon"], resume["landmark"]) == (None, None, None)
    r = client.patch(f"/listings/{resume['id']}", json={"lat": 40.4, "lon": 49.87}, headers=h)
    assert r.status_code == 200 and r.json()["lat"] is None
    assert titles(client, offer_type="Вакансия", metro="Нариман Нариманов") == {"Вакансия"}
    points = client.get("/listings/points", params={"category": "jobs"}).json()["points"]
    assert [p["id"] for p in points] == [vacancy["id"]]


def test_jobs_have_no_residential_complex(client):
    from app.agent.tools import TOOLS

    tool = next(t for t in TOOLS if t.name == "search_jobs")
    fields = tool.args_schema.model_fields
    assert "metro" in fields and "complex" not in fields
    cat = client.get("/categories/jobs").json()
    assert cat["location"] and not cat["complexes"]


def test_map_points_hide_removed_fields(client, make_user, make_listing):
    h, _ = make_user()
    item = job(make_listing, h, "Охранник", 650)
    with SessionLocal() as db:
        row = db.get(Listing, item["id"])
        row.attrs, row.lat, row.lon = {**row.attrs, "gender": "Мужской"}, 40.4, 49.87
        db.commit()
    point = client.get("/listings/points", params={"category": "jobs"}).json()["points"][0]
    assert "gender" not in point["attrs"]


def test_company_vacancies_and_vacancy_page(client, make_user, make_listing):
    h, _ = make_user()
    first = make_listing(h, category="jobs", title="Курьер", price=700, description="Доставка по городу",
                         attrs={"offer_type": "Вакансия", "position": "Курьер", "job_category": "Другое",
                                "employment": "Полный день", "salary_to": 1000, "company": "Test MMC"})
    job(make_listing, h, "Бухгалтер", 900, company="test mmc")
    job(make_listing, h, "Чужая", 900, company="Other MMC")
    assert titles(client, offer_type="Вакансия", company="Test MMC") == {"Курьер", "Бухгалтер"}
    html = client.get(f"/listing/{first['id']}").text
    assert '"@type": "JobPosting"' in html and "700–1 000 AZN" in html and '"@type": "Product"' not in html
    resume = job(make_listing, h, "Резюме", 500, offer="Резюме")
    assert "ld+json" not in client.get(f"/listing/{resume['id']}").text


def test_profession_found_in_both_languages(client, make_user, make_listing):
    h, _ = make_user()
    job(make_listing, h, "Mühasib", 900)
    job(make_listing, h, "Водитель", 700)
    job(make_listing, h, "Tibb bacısı", 600)
    job(make_listing, h, "İnşaatçı", 800)
    for q in ("бухгалтер", "бухгалтером", "muhasib"):
        assert titles(client, q=q) == {"Mühasib"}, q
    assert titles(client, q="sürücü") == {"Водитель"}
    assert titles(client, q="медсестра") == {"Tibb bacısı"}
    assert titles(client, q="строитель") == {"İnşaatçı"}
    assert titles(client, q="повар") == set()


def test_median_salary_needs_profession_and_five_vacancies(client, make_user, make_listing):
    h, _ = make_user()
    for i, low in enumerate((500, 600, 700, 800)):
        job(make_listing, h, f"Курьер {i}", low, salary_to=low + 200)
    assert client.get("/listings/salary", params={"q": "курьер"}).json() == {}
    job(make_listing, h, "Kuryer", 900, salary_to=1100)
    data = client.get("/listings/salary", params={"q": "курьер"}).json()
    assert (data["n"], data["median"]) == (5, 800)  # середины диапазонов: 600..1000
    assert client.get("/listings/salary").json() == {}


def test_job_wishes_and_empty_search_hints(client, make_user, make_listing):
    from app.agent.tools import TOOLS
    from app.core.wishes import matched

    assert matched(["студентам"], "Можно без опыта студентам") == ["студентам"]
    assert matched(["студентам"], "Студентов не берём") == []
    h, _ = make_user()
    job(make_listing, h, "Официант", 600, experience="1–3 года")
    tool = next(t for t in TOOLS if t.name == "search_jobs")
    msg = tool.invoke({"type": "tool_call", "id": "2", "name": "search_jobs", "args": {"price_min": 700}})
    assert [s["label"] for s in msg.artifact["suggestions"]] == ["зарплата от 560 AZN"]


def _expire(listing_id):
    with SessionLocal() as db:
        db.get(Listing, listing_id).expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()


def test_expired_vacancy_leaves_search_until_renewed(client, make_user, make_listing):
    h, _ = make_user()
    other, _ = make_user("other")
    item = job(make_listing, h, "Курьер", 700)
    assert item["expires_at"] and not item["expired"]
    _expire(item["id"])
    assert titles(client) == set()
    assert client.get(f"/listings/{item['id']}").json()["expired"]
    assert client.get(f"/listings/{item['id']}/phone").status_code == 404
    assert "noindex" in client.get(f"/listing/{item['id']}").text
    assert f"/listing/{item['id']}<" not in client.get("/sitemap.xml").text
    assert client.post(f"/listings/{item['id']}/renew", headers=other).status_code == 403
    r = client.post(f"/listings/{item['id']}/renew", headers=h)
    assert r.status_code == 200 and not r.json()["expired"]
    assert titles(client) == {"Курьер"}
    assert make_listing(h)["expires_at"]  # у квартир и машин тоже есть срок


def test_money_request_warning():
    from app.core.scam import asks_money

    for text in ("Вступительный взнос 20 манат", "Нужно оплатить форму", "Обучение платное", "Qeydiyyat haqqı 10 AZN"):
        assert asks_money(text), text
    for text in ("Без вступительных взносов", "Предоплата не нужна", "Оплата два раза в месяц",
                 "Оплачиваем обучение", "Ödəniş yoxdur, qeydiyyat haqqı tələb olunmur"):
        assert not asks_money(text), text


def test_company_is_verified_only_by_admin_and_only_for_its_name(client, make_user, make_listing):
    h, user_id = make_user()
    admin, _ = make_user("admin", admin=True)
    item = job(make_listing, h, "Курьер", 700, company="Test MMC")
    assert not item["company_verified"]
    url = f"/admin/users/{user_id}/company"
    assert client.put(url, json={"name": "Test MMC"}, headers=h).status_code == 403
    assert client.put(url, json={"name": "test mmc"}, headers=admin).status_code == 204
    assert client.get(f"/listings/{item['id']}").json()["company_verified"]
    assert not job(make_listing, h, "Чужое имя", 700, company="Other")["company_verified"]
    assert client.delete(url, headers=admin).status_code == 204
    assert not client.get(f"/listings/{item['id']}").json()["company_verified"]


def test_price_history_keeps_previous_prices(client, make_user, make_listing):
    h, _ = make_user()
    item = make_listing(h)
    assert item["price_history"] == []
    r = client.patch(f"/listings/{item['id']}", json={"price": 750}, headers=h)
    assert [x["price"] for x in r.json()["price_history"]] == [800]
    r = client.patch(f"/listings/{item['id']}", json={"title": "Новое название"}, headers=h)
    assert len(r.json()["price_history"]) == 1
