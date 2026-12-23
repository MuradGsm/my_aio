"""Уведомления. Пока без почты: письмо пишется в лог сервера.

Когда появится домен и SMTP, меняется только send_email; вызывающий код не трогаем.
"""
import logging

log = logging.getLogger("uvicorn.error")


def send_email(to: str, subject: str, body: str) -> None:
    log.info("ПИСЬМО (не отправлено) кому=%s тема=%r текст=%r", to, subject, body)
