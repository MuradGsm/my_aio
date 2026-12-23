def post(make_listing, headers, title, offer):
    return make_listing(headers, category="jobs", title=title, price=700,
                        attrs={"offer_type": offer, "position": title, "job_category": "Другое",
                               "employment": "Полный день"})


def test_apply_and_employer_cabinet(client, make_user, make_listing, caplog):
    boss, _ = make_user("boss")
    worker, _ = make_user("worker")
    stranger, _ = make_user("stranger")
    vacancy = post(make_listing, boss, "Курьер", "Вакансия")
    resume = post(make_listing, worker, "Ищу работу", "Резюме")
    body = {"vacancy_id": vacancy["id"], "resume_id": resume["id"], "message": "Готов начать"}

    assert client.post("/applications", json=body).status_code == 401
    assert client.post("/applications", json=body, headers=stranger).status_code == 422  # чужое резюме
    with caplog.at_level("INFO", logger="uvicorn.error"):
        r = client.post("/applications", json=body, headers=worker)
    assert r.status_code == 201, r.text
    assert "Новый отклик" in caplog.text
    assert client.post("/applications", json=body, headers=worker).status_code == 409

    url = f"/applications/{r.json()['id']}"
    (row,) = client.get("/applications/incoming", headers=boss).json()
    assert row["resume"]["title"] == "Ищу работу" and row["phone"] == "+994501234567"
    assert client.get("/applications/incoming", headers=stranger).json() == []
    assert client.patch(url, json={"status": "invited"}, headers=worker).status_code == 404
    assert client.patch(url, json={"status": "invited"}, headers=boss).status_code == 200
    (mine,) = client.get("/applications/mine", headers=worker).json()
    assert mine["status"] == "invited" and "phone" not in mine
    assert client.delete(url, headers=boss).status_code == 404
    assert client.delete(url, headers=worker).status_code == 204
    assert client.get("/applications/incoming", headers=boss).json() == []


def test_cannot_apply_to_own_or_closed_vacancy(client, make_user, make_listing):
    boss, _ = make_user("boss")
    worker, _ = make_user("worker")
    vacancy = post(make_listing, boss, "Курьер", "Вакансия")
    own = post(make_listing, boss, "Моё резюме", "Резюме")
    resume = post(make_listing, worker, "Ищу работу", "Резюме")
    body = {"vacancy_id": vacancy["id"], "resume_id": own["id"]}
    assert client.post("/applications", json=body, headers=boss).status_code == 422
    client.patch(f"/listings/{vacancy['id']}", json={"status": "hidden"}, headers=boss)
    body["resume_id"] = resume["id"]
    assert client.post("/applications", json=body, headers=worker).status_code == 404
