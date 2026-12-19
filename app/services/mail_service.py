import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings

log = logging.getLogger("uvicorn.error")


def send_reset_link(email: str, link: str) -> None:
    if not settings.smtp_host:
        log.warning("SMTP не настроен. Ссылка для сброса пароля (%s): %s", email, link)
        return
    msg = EmailMessage()
    msg["Subject"] = "Avto AI: восстановление пароля"
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = email
    msg.set_content(
        f"Чтобы задать новый пароль, откройте ссылку (действует 30 минут):\n{link}\n\n"
        "Если вы этого не запрашивали, ничего делать не нужно."
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
            s.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    except Exception:
        log.exception("Не удалось отправить письмо")
