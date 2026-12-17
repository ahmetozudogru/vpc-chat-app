import base64
import hashlib
import hmac
import json
import os
import time
import asyncio
from typing import Annotated
from fastapi import FastAPI, Header, HTTPException, status, WebSocket, WebSocketDisconnect
import psycopg
from psycopg import errors as pg_errors
from pydantic import BaseModel, Field, StringConstraints
from pwdlib import PasswordHash

app = FastAPI(title="VPC Chat App")
password_hasher = PasswordHash.recommended()
TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24 saat


class AuthRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=32)]
    password: str = Field(min_length=8, max_length=128)


def get_auth_secret() -> str:
    secret = os.getenv("AUTH_SECRET")
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AUTH_SECRET is not set",
        )
    return secret


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_access_token(user_id: int, username: str) -> str:
    payload = {
        "sub": user_id,
        "username": username,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    encoded_payload = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signature = hmac.new(
        get_auth_secret().encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded_payload}.{_b64url_encode(signature)}"


def verify_access_token(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 2:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token format",
        )
    encoded_payload, encoded_sig = parts
    expected_sig = hmac.new(
        get_auth_secret().encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        actual_sig = _b64url_decode(encoded_sig)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token signature encoding",
        ) from exc

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token signature",
        )

    try:
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        ) from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
        )

    return payload


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    token = authorization.removeprefix("Bearer ").strip()
    return verify_access_token(token)


def get_db_connection():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="DATABASE_URL is not set",
        )
    try:
        return psycopg.connect(database_url, connect_timeout=3)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database error: {exc}",
        ) from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    return {"status": "ok", "db": "connected"}


@app.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: AuthRequest):
    username = payload.username
    hashed = password_hasher.hash(payload.password)

    with get_db_connection() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (username, password_hash)
                    VALUES (%s, %s)
                    RETURNING id, username, created_at
                    """,
                    (username, hashed),
                )
                row = cur.fetchone()
        except pg_errors.UniqueViolation as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already exists",
            ) from exc

    return {
        "id": row[0],
        "username": row[1],
        "created_at": row[2].isoformat(),
    }


@app.post("/auth/login")
def login(payload: AuthRequest):
    username = payload.username

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username, password_hash
                FROM users
                WHERE username = %s
                """,
                (username,),
            )
            user = cur.fetchone()

    if not user or not password_hasher.verify(payload.password, user[2]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_access_token(user_id=user[0], username=user[1])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user[0],
        "username": user[1],
    }


@app.get("/auth/me")
def me(authorization: str | None = Header(default=None)):
    user = get_current_user(authorization)
    return {
        "user_id": user["sub"],
        "username": user["username"],
    }

connected: set[WebSocket] = set()


async def broadcast(message: dict):
    for client in list(connected):
        try:
            await client.send_json(message)
        except (WebSocketDisconnect, RuntimeError):
            connected.discard(client)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        first = await asyncio.wait_for(websocket.receive_json(), timeout=5)
        user = verify_access_token(first["token"])
    except WebSocketDisconnect:
        return
    except (TimeoutError, HTTPException, KeyError, TypeError, ValueError, AttributeError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.send_json({"type": "ready", "username": user["username"]})
    connected.add(websocket)

    try:
        while True:
            text = await websocket.receive_text()
            await broadcast(
                {"type": "message", "username": user["username"], "text": text}
            )
    except WebSocketDisconnect:
        pass
    finally:
        connected.discard(websocket)
