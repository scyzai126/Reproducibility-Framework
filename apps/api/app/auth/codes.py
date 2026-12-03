"""One-time login codes: the approved list, issuing, verifying, and the limits that make
six digits safe to use.

Everything is held in memory. The API runs as one process, a code lives for minutes, and
losing them on a restart only means asking for a new one.
"""

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from typing import Callable

from app.config import settings

CODE_DIGITS = 6
MAX_ATTEMPTS = 5  # wrong guesses before a code is thrown away
REQUEST_COOLDOWN_S = 60  # between two code requests for one address
REQUESTS_PER_HOUR = 5  # per address
MAX_TRACKED_EMAILS = 5000  # bound on the request history, whoever is asking
_HOUR_S = 3600


class RateLimited(Exception):
    """This address has asked for too many codes too quickly."""


def normalize_email(raw: str) -> str:
    return raw.strip().lower()


def allowed_emails() -> frozenset[str]:
    parts = (normalize_email(part) for part in settings.AUTH_ALLOWED_EMAILS.split(","))
    return frozenset(part for part in parts if part)


def is_allowed(email: str) -> bool:
    return normalize_email(email) in allowed_emails()


def _hash(email: str, code: str) -> str:
    return hashlib.sha256(f"{email}:{code}".encode()).hexdigest()


@dataclass
class _Pending:
    code_hash: str
    expires_at: float
    attempts: int = 0


class CodeStore:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._pending: dict[str, _Pending] = {}
        self._requests: dict[str, list[float]] = {}

    def note_request(self, email: str) -> None:
        """Count one code request for this address, or raise RateLimited.

        Applied to every address, approved or not, so the limit says nothing about the list.
        """
        now = self._clock()
        self._forget_old_requests(now)
        times = self._requests.get(email, [])
        if times and now - times[-1] < REQUEST_COOLDOWN_S:
            raise RateLimited
        if len(times) >= REQUESTS_PER_HOUR:
            raise RateLimited
        if email not in self._requests and len(self._requests) >= MAX_TRACKED_EMAILS:
            del self._requests[next(iter(self._requests))]
        self._requests[email] = [*times, now]

    def _forget_old_requests(self, now: float) -> None:
        for email in list(self._requests):
            recent = [t for t in self._requests[email] if now - t < _HOUR_S]
            if recent:
                self._requests[email] = recent
            else:
                del self._requests[email]

    def issue(self, email: str) -> str:
        """A fresh code for this address. Any earlier code stops working."""
        code = f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"
        ttl = settings.AUTH_CODE_TTL_MINUTES * 60
        self._pending[email] = _Pending(_hash(email, code), self._clock() + ttl)
        return code

    def verify(self, email: str, code: str) -> bool:
        """True once for the right code, in time. A code dies on use, expiry or too many misses."""
        pending = self._pending.get(email)
        if pending is None:
            return False
        if self._clock() >= pending.expires_at:
            del self._pending[email]
            return False
        if hmac.compare_digest(pending.code_hash, _hash(email, code.strip())):
            del self._pending[email]
            return True
        pending.attempts += 1
        if pending.attempts >= MAX_ATTEMPTS:
            del self._pending[email]
        return False
