"""Login endpoints: ask for a code, trade it for a session, read the session, end it."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from app.auth import mailer
from app.auth.codes import CodeStore, RateLimited, is_allowed, normalize_email
from app.auth.session import clear_session_cookie, require_user, set_session_cookie

router = APIRouter(prefix="/auth", tags=["auth"])

store = CodeStore()


class CodeRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)


class VerifyRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    code: str = Field(min_length=1, max_length=16)


@router.post("/request-code")
async def request_code(body: CodeRequest, background: BackgroundTasks):
    """The same answer for every address, so the approved list cannot be read off this
    endpoint. The email goes out after the response for the same reason."""
    email = normalize_email(body.email)
    try:
        store.note_request(email)
    except RateLimited:
        raise HTTPException(
            status_code=429, detail="Too many code requests. Wait a minute and try again."
        ) from None
    if is_allowed(email):
        background.add_task(mailer.send_login_code, email, store.issue(email))
    return {"ok": True}


@router.post("/verify")
async def verify(body: VerifyRequest, response: Response):
    email = normalize_email(body.email)
    if not (is_allowed(email) and store.verify(email, body.code)):
        raise HTTPException(status_code=401, detail="Invalid or expired code")
    set_session_cookie(response, email)
    return {"email": email}


@router.get("/me")
async def me(email: str = Depends(require_user)):
    return {"email": email}


@router.post("/logout")
async def logout(response: Response):
    clear_session_cookie(response)
    return {"ok": True}
