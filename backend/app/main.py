import asyncio
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, status, WebSocket, WebSocketDisconnect
from psycopg import errors as pg_errors
from pydantic import BaseModel, Field, StringConstraints

from app.db import get_db_connection
from app.security import (
    create_access_token,
    get_current_user,
    password_hasher,
    verify_access_token,
)

app = FastAPI(title="VPC Chat App")


class AuthRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=32)]
    password: str = Field(min_length=8, max_length=128)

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
