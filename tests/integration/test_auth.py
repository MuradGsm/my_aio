def test_register_login_me(client, make_user):
    make_user("ali")
    r = client.post("/auth/login", json={"email": "ali@example.com", "password": "secret123"})
    assert r.status_code == 200
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email"] == "ali@example.com"
    assert "password" not in me.text


def test_duplicate_email(client, make_user):
    make_user("ali")
    r = client.post("/auth/register", json={
        "email": "ali@example.com", "password": "secret123", "name": "x", "phone": "+994501234567",
    })
    assert r.status_code == 409


def test_bad_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_password_guessing_is_limited(client, make_user):
    make_user("ali")
    codes = [
        client.post("/auth/login", json={"email": "ali@example.com", "password": "wrong"}).status_code
        for _ in range(6)
    ]
    assert codes == [401] * 5 + [429]
