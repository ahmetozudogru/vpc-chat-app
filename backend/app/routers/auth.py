from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import errors as pg_errors
from pydantic import BaseModel, Field, StringConstraints

from app.db import get_db_connection
from app.security import create_access_token, get_current_user, password_hasher

router = APIRouter(prefix="/auth")


class AuthRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=32)]
    password: str = Field(min_length=8, max_length=128)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: AuthRequest):
    hashed = password_hasher.hash(payload.password)
    with get_db_connection() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (username, password_hash) VALUES (%s, %s) "
                    "RETURNING id, username, created_at",
                    (payload.username, hashed),
                )
                row = cur.fetchone()
        except pg_errors.UniqueViolation as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already exists",
            ) from exc
    return {"id": row[0], "username": row[1], "created_at": row[2].isoformat()}


@router.post("/login")
def login(payload: AuthRequest):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, password_hash FROM users WHERE username = %s",
                (payload.username,),
            )
            user = cur.fetchone()

    if not user or not password_hasher.verify(payload.password, user[2]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return {
        "access_token": create_access_token(user_id=user[0], username=user[1]),
        "token_type": "bearer",
        "user_id": user[0],
        "username": user[1],
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user_id": user["sub"], "username": user["username"]}
