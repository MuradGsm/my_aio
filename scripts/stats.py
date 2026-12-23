"""Отчёт за 30 дней: python -m scripts.stats"""
import json

from app.core.db import SessionLocal
from app.services.stats_service import summary

with SessionLocal() as db:
    print(json.dumps(summary(db), ensure_ascii=False, indent=2))
