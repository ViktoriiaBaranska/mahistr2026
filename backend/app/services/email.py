"""Verification e-mails. Without SMTP settings (dev) the link is only written to the log."""
from __future__ import annotations

import logging
import smtplib
from email.mime.text import MIMEText
from email.utils import formataddr

from ..core.config import get_settings

log = logging.getLogger("foodest.email")


def verification_link(token: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}/verify/{token}"


def send_verification_email(to_email: str, token: str) -> None:
    s = get_settings()
    link = verification_link(token)
    if not s.smtp_host:
        log.warning("SMTP not configured — verification link for %s: %s", to_email, link)
        return
    body = f"Вітаємо!\n\nПідтвердіть електронну адресу за посиланням:\n{link}\n\nFoodEstimation"
    msg = MIMEText(body, _charset="utf-8")
    msg["Subject"] = "Підтвердження електронної пошти"
    msg["From"] = formataddr(("FoodEstimation", s.smtp_from or s.smtp_user))
    msg["To"] = to_email
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as server:
            server.starttls()
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password)
            server.send_message(msg)
    except Exception:  # registration must not fail because of e-mail
        log.exception("failed to send verification e-mail to %s (link: %s)", to_email, link)
