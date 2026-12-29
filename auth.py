"""One shared password. Logging in gives the browser a signed cookie that lasts a week."""
import hmac
import os
import time
from threading import Lock

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

COOKIE = "session"
WEEK = 7 * 24 * 60 * 60
router = APIRouter()
one_try_at_a_time = Lock()


def password():
    value = os.environ.get("APP_PASSWORD", "")
    if len(value) < 10:
        raise SystemExit("Set APP_PASSWORD in .env.local, with at least 10 characters.")
    return value


def sign(expires):
    """Signed with the password, so changing it logs everyone out."""
    return hmac.new(password().encode(), f"session {expires}".encode(), "sha256").hexdigest()


def require_login(request: Request):
    expires, _, signature = request.cookies.get(COOKIE, "").partition(".")
    if not (expires.isascii() and expires.isdigit() and hmac.compare_digest(sign(expires).encode(), signature.encode()) and int(expires) > time.time()):
        raise HTTPException(401, "Please log in.")


class Login(BaseModel):
    password: str


@router.post("/login", status_code=204)
def login(attempt: Login, request: Request, response: Response):
    # A wrong password costs a second, and only one try runs at a time, so guessing is slow.
    if not one_try_at_a_time.acquire(timeout=2):
        raise HTTPException(429, "Too many people are logging in. Try again in a moment.")
    try:
        if not hmac.compare_digest(attempt.password.encode(errors="replace"), password().encode()):
            time.sleep(1)
            raise HTTPException(401, "That password is not right.")
    finally:
        one_try_at_a_time.release()
    expires = int(time.time()) + WEEK
    # Not sent on requests from other sites (samesite), not readable by scripts (httponly).
    secure = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(COOKIE, f"{expires}.{sign(expires)}", max_age=WEEK, httponly=True, samesite="lax", secure=secure)


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE)
