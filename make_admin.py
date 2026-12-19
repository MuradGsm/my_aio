"""Назначить админа:  python make_admin.py you@mail.com
Снять права:          python make_admin.py you@mail.com --remove"""
import sys

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import User

if len(sys.argv) < 2:
    sys.exit(__doc__)

email = sys.argv[1].strip().lower()
with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        sys.exit(f"Пользователь {email} не найден. Сначала зарегистрируйся на сайте.")
    user.is_admin = "--remove" not in sys.argv
    db.commit()
    print(f"{email}: {'админ' if user.is_admin else 'обычный пользователь'}")
