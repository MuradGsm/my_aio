"""Рассылка по подпискам и напоминания. Ставится в cron, например раз в день:
0 9 * * * cd /путь/к/проекту && venv/bin/python -m scripts.send_notifications
"""
import logging

from app.core.db import SessionLocal
from app.services.subscription_service import SubscriptionService

logging.basicConfig(level=logging.INFO, format="%(message)s")

with SessionLocal() as db:
    service = SubscriptionService(db)
    print(f"Подписки: {service.send_digests()}, напоминания: {service.send_reminders()}")
