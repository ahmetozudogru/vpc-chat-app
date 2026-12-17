from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException,status
from pydantic import BaseModel, StringConstraints
from psycopg import errors as pg_errors

from app.db import get_db_connection
from app.security import get_current_user

router = APIRouter(prefix="/channels")


class ChannelCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_channel(payload: ChannelCreate, user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO channels (type, name, created_by) "
                "VALUES ('group', %s, %s) RETURNING id",
                (payload.name, user["sub"]),
            )
            channel_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO channel_members (channel_id, user_id) VALUES (%s, %s)",
                (channel_id, user["sub"]),
            )
    return {"id": channel_id, "type": "group", "name": payload.name}


@router.get("")
def list_channels(user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT c.id, c.type, c.name FROM channels c "
                "JOIN channel_members m ON m.channel_id = c.id "
                "WHERE m.user_id = %s ORDER BY c.id",
                (user["sub"],),
            )
            rows = cur.fetchall()
    return [{"id": r[0], "type": r[1], "name": r[2]} for r in rows]

class MemberAdd(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=32)]


@router.post("/{channel_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(channel_id: int, payload: MemberAdd, user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT type, created_by FROM channels WHERE id = %s", (channel_id,))
            channel = cur.fetchone()
            if not channel:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Channel not found")
            if channel[0] != "group" or channel[1] != user["sub"]:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed to add members")

            cur.execute("SELECT id FROM users WHERE username = %s", (payload.username,))
            target = cur.fetchone()
            if not target:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

            try:
                cur.execute(
                    "INSERT INTO channel_members (channel_id, user_id) VALUES (%s, %s)",
                    (channel_id, target[0]),
                )
            except pg_errors.UniqueViolation as exc:
                raise HTTPException(status.HTTP_409_CONFLICT, "Already a member") from exc
    return {"channel_id": channel_id, "username": payload.username}
