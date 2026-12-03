"""The signed session cookie, and the dependency that requires one.

The cookie carries the signed-in address and nothing else; nothing is stored server-side.
The approved list is checked again on every request, so taking an address off the list
ends its session at the next restart whatever cookie it still holds.
"""

import logging
import secrets

from fastapi import HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.auth.codes import is_allowed
from app.config import settings

logger = logging.getLogger(__name__)

COOKIE_NAME = "session"

_secret = settings.AUTH_SECRET_KEY
if not _secret:
    _secret = secrets.token_urlsafe(32)
    logger.warning("AUTH_SECRET_KEY is not set: using a random key, so a restart signs everyone out")
_serializer = URLSafeTimedSerializer(_secret, salt="login-session")


def _max_age_seconds() -> int:
    return settings.AUTH_SESSION_DAYS * 86400


def make_session_token(email: str) -> str:
    return _serializer.dumps({"email": email})


def read_session_token(token: str) -> str | None:
    """The address a token was signed for, or None if it is forged, altered or too old."""
    try:
        data = _serializer.loads(token, max_age=_max_age_seconds())
    except BadSignature:  # SignatureExpired is a BadSignature
        return None
    email = data.get("email") if isinstance(data, dict) else None
    return email if isinstance(email, str) else None


async def require_user(request: Request) -> str:
    """The signed-in, still-approved address — or a 401."""
    token = request.cookies.get(COOKIE_NAME)
    email = read_session_token(token) if token else None
    if email is None or not is_allowed(email):
        raise HTTPException(status_code=401, detail="Not signed in")
    return email


def set_session_cookie(response: Response, email: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        make_session_token(email),
        max_age=_max_age_seconds(),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        COOKIE_NAME, path="/", httponly=True, secure=settings.AUTH_COOKIE_SECURE, samesite="lax"
    )
