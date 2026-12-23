def test_stats_count_searches_empty_results_and_phone(client, make_user, make_listing):
    owner, _ = make_user()
    admin, _ = make_user("admin", admin=True)
    item = make_listing(owner, title="Квартира у моря")
    client.get("/listings", params={"q": "Квартира"})
    client.get("/listings", params={"q": "яхта", "category": "realty"})
    client.get(f"/listings/{item['id']}/phone")
    assert client.get("/admin/stats", headers=owner).status_code == 403
    data = client.get("/admin/stats", headers=admin).json()
    assert data["totals"] == {"search": 1, "empty": 1, "phone": 1}
    assert data["not_found"] == [{"value": "яхта", "n": 1}]
