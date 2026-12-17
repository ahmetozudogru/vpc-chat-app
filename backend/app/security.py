import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Header, HTTPException, status
from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()
TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24 hours


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def get_auth_secret() -> bytes:
    secret = os.getenv("AUTH_SECRET")
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AUTH_SECRET is not set",
        )
    return secret.encode("utf-8")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def _sign(encoded_payload: str) -> bytes:
    return hmac.new(
        get_auth_secret(), encoded_payload.encode("ascii"), hashlib.sha256
    ).digest()


def create_access_token(user_id: int, username: str) -> str:
    payload = {
        "sub": user_id,
        "username": username,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    encoded_payload = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    return f"{encoded_payload}.{_b64url_encode(_sign(encoded_payload))}"


def verify_access_token(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 2:
        raise unauthorized("Invalid token format")
    encoded_payload, encoded_sig = parts
    try:
        actual_sig = _b64url_decode(encoded_sig)
    except Exception as exc:
        raise unauthorized("Invalid token signature encoding") from exc

    if not hmac.compare_digest(_sign(encoded_payload), actual_sig):
        raise unauthorized("Invalid token signature")

    try:
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except Exception as exc:
        raise unauthorized("Invalid token payload") from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise unauthorized("Token expired")

    return payload


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise unauthorized("Missing or invalid Authorization header")
    token = authorization.removeprefix("Bearer ").strip()
    return verify_access_token(token)
