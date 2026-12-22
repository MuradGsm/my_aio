import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.categories import CATEGORIES
from app.core import cache
from app.core.db import SessionLocal, engine
from app.main import app
from app.models import Category, User

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def schema():
    # Перед каждым тестом таблицы очищаются, поэтому только база с именем *_test
    assert engine.url.database.endswith("_test"), "Нужна отдельная тестовая база *_test"
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True)


@pytest.fixture(autouse=True)
def clean(schema):
    with engine.begin() as c:
        tables = c.execute(text(
            "select tablename from pg_tables where schemaname='public' and tablename <> 'alembic_version'"
        )).scalars().all()
        c.execute(text(f"truncate {', '.join(tables)} restart identity cascade"))
    cache.client.flushdb()
    cache._version = ("0", 0.0)
    with SessionLocal() as db:
        for slug, spec in CATEGORIES.items():
            db.add(Category(slug=slug, title=spec["title"], fields=spec["fields"]))
        db.commit()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def make_user(client):
    def make(name="user", admin=False):
        r = client.post("/auth/register", json={
            "email": f"{name}@example.com", "password": "secret123", "name": name, "phone": "+994501234567",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        if admin:
            with SessionLocal() as db:
                db.get(User, data["user"]["id"]).is_admin = True
                db.commit()
        return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]["id"]

    return make


@pytest.fixture
def make_listing(client):
    def make(headers, **over):
        body = {
            "category": "realty", "city": "Баку", "price": 800, "title": "Квартира в Ясамале",
            "attrs": {"prop_type": "Квартира", "deal": "Аренда", "rooms": 2, "area": 60},
        } | over
        r = client.post("/listings", json=body, headers=headers)
        assert r.status_code == 201, r.text
        return r.json()

    return make
