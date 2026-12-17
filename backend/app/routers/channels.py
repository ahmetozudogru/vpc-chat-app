from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, StringConstraints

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
