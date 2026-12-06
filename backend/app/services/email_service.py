from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

from app.core.config import settings

logger = logging.getLogger("auction.email")


@dataclass
class SentEmail:
    to: str
    subject: str
    body: str
    token_preview: str = ""


class LocalConsoleEmailAdapter:
    """Development email adapter that logs emails to stdout and retains an in-memory outbox for inspection/testing."""

    def __init__(self) -> None:
        self.outbox: List[SentEmail] = []

    def send_email(self, to: str, subject: str, body: str, token_preview: str = "") -> None:
        entry = SentEmail(to=to, subject=subject, body=body, token_preview=token_preview)
        self.outbox.append(entry)
        logger.info(
            "DEV EMAIL [%s] -> To: %s | Subject: %s | Body: %s",
            settings.EMAIL_FROM,
            to,
            subject,
            body,
        )


email_service = LocalConsoleEmailAdapter()
