"""Sends the login code by SMTP. With no SMTP_HOST it logs the code instead (development)."""

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger(__name__)

_SMTP_TIMEOUT_S = 20
_IMPLICIT_TLS_PORT = 465


def _message(email: str, code: str) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"Your login code: {code}"
    message["From"] = settings.SMTP_FROM or settings.SMTP_USER
    message["To"] = email
    message.set_content(
        f"Your login code is {code}\n\n"
        f"It expires in {settings.AUTH_CODE_TTL_MINUTES} minutes and works once.\n"
        "If you did not ask for it, you can ignore this email.\n"
    )
    return message


def _send_smtp(email: str, code: str) -> None:
    context = ssl.create_default_context()
    if settings.SMTP_PORT == _IMPLICIT_TLS_PORT:
        smtp = smtplib.SMTP_SSL(
            settings.SMTP_HOST, settings.SMTP_PORT, timeout=_SMTP_TIMEOUT_S, context=context
        )
    else:
        smtp = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=_SMTP_TIMEOUT_S)
    with smtp:
        if settings.SMTP_PORT != _IMPLICIT_TLS_PORT:
            smtp.starttls(context=context)
        if settings.SMTP_USER:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(_message(email, code))


async def send_login_code(email: str, code: str) -> None:
    """Never raises: it runs after the response has gone, so a failure can only be logged."""
    if not settings.SMTP_HOST:
        logger.warning("SMTP_HOST is not set, no email sent. Login code for %s: %s", email, code)
        return
    try:
        await asyncio.to_thread(_send_smtp, email, code)
    except Exception:
        logger.exception("Could not send the login code to %s", email)
