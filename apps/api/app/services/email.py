"""Transactional email. Backends: console (dev, logs the message), smtp, brevo (HTTPS API), memory (tests)."""
from __future__ import annotations

import html
import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import parseaddr

from app.core.config import get_settings

log = logging.getLogger(__name__)


@dataclass
class SentEmail:
    to: str
    subject: str
    text: str


OUTBOX: list[SentEmail] = []  # used only by the "memory" backend (tests)


def send_email(to: str, subject: str, text: str) -> bool:
    s = get_settings()
    if s.email_backend == "memory":
        OUTBOX.append(SentEmail(to, subject, text))
        return True
    if s.email_backend == "console":
        log.info("EMAIL (console backend)\nTo: %s\nSubject: %s\n\n%s", to, subject, text)
        return True
    if s.email_backend == "brevo":
        return _send_brevo(to, subject, text)
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.email_from, to, subject
    msg.set_content(text)
    host = s.smtp_host or "localhost"
    password = (s.smtp_password or "").replace(" ", "")
    try:
        ctx = ssl.create_default_context()
        if s.smtp_port == 465:
            smtp = smtplib.SMTP_SSL(host, 465, timeout=15, context=ctx)
        else:
            smtp = smtplib.SMTP(host, s.smtp_port, timeout=15)
            if s.smtp_use_tls:
                smtp.starttls(context=ctx)
        with smtp:
            if s.smtp_username:
                smtp.login(s.smtp_username, password)
            smtp.send_message(msg)
        return True
    except Exception as exc:
        log.exception("Failed to send email to %s via %s:%s (%s)", to, host, s.smtp_port, type(exc).__name__)
        return False


def _send_brevo(to: str, subject: str, text: str) -> bool:
    """Brevo transactional API over HTTPS — works where SMTP ports are blocked or intercepted."""
    import httpx
    s = get_settings()
    name, address = parseaddr(s.email_from)
    body_html = "<br>".join(html.escape(line) for line in text.split("\n"))
    payload = {"sender": {"name": name or "ShelfScanner", "email": address}, "to": [{"email": to}],
               "subject": subject, "textContent": text,
               "htmlContent": f"<html><body style='font-family:sans-serif;line-height:1.5'>{body_html}</body></html>"}
    try:
        r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=15,
                       headers={"api-key": s.brevo_api_key or "", "accept": "application/json"})
        if r.status_code == 201:
            return True
        log.error("Brevo rejected the email to %s: HTTP %s %s", to, r.status_code, r.text[:300])
    except Exception as exc:
        log.exception("Failed to reach Brevo for %s (%s)", to, type(exc).__name__)
    return False


def link(path: str) -> str:
    return get_settings().frontend_url.rstrip("/") + path


def verification_email(to: str, name: str, token: str) -> bool:
    url = link(f"/verify-email?token={token}")
    return send_email(to, "Verify your ShelfScanner email",
                      f"Hi {name},\n\nConfirm your email address to finish setting up ShelfScanner:\n{url}\n\n"
                      f"This link expires in {get_settings().email_token_hours} hours. "
                      "If you didn't create an account, you can ignore this email.")


def password_reset_email(to: str, name: str, token: str) -> bool:
    url = link(f"/reset-password?token={token}")
    return send_email(to, "Reset your ShelfScanner password",
                      f"Hi {name},\n\nUse this link to choose a new password:\n{url}\n\n"
                      f"It expires in {get_settings().reset_token_minutes} minutes and can be used once. "
                      "If you didn't request this, no action is needed — your password is unchanged.")


def security_email(to: str, name: str, event: str) -> bool:
    return send_email(to, f"ShelfScanner security alert: {event}",
                      f"Hi {name},\n\nThis is a confirmation that the following happened on your account: {event}.\n"
                      "If this wasn't you, reset your password immediately.")