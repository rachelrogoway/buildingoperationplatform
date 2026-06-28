"""Email service — sends alert notifications to building manager via SMTP."""
from __future__ import annotations

import asyncio
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)


async def send_alert_email(
    subject: str,
    body: str,
    html_body: Optional[str] = None,
    to_email: Optional[str] = None,
) -> bool:
    settings = get_settings()
    recipient = to_email or settings.building_manager_email

    await _broadcast_email_preview(recipient, subject, body)

    if not settings.smtp_host:
        logger.warning("No SMTP_HOST configured — email not sent (dashboard preview only)")
        return False

    def _send() -> None:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from
        msg["To"] = recipient
        msg.attach(MIMEText(body, "plain"))
        if html_body:
            msg.attach(MIMEText(html_body, "html"))
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.ehlo()
            if settings.smtp_username and settings.smtp_password:
                smtp.starttls()
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.sendmail(settings.smtp_from, [recipient], msg.as_string())

    try:
        await asyncio.get_event_loop().run_in_executor(None, _send)
        logger.info("Email sent via %s to %s — %s", settings.smtp_host, recipient, subject)
        return True
    except Exception as exc:
        logger.error("SMTP send failed: %s", exc)
        return False


async def _broadcast_email_preview(recipient: str, subject: str, body: str) -> None:
    try:
        from app.api.websocket import ws_manager
        await ws_manager.broadcast({
            "type": "email_sent",
            "data": {"to": recipient, "subject": subject, "body": body},
        })
    except Exception as exc:
        logger.debug("Failed to broadcast email preview: %s", exc)
