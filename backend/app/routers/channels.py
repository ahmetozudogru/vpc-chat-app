from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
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
                "SELECT c.id, c.type, COALESCE(c.name, u.username) FROM channels c "
                "JOIN channel_members m ON m.channel_id = c.id "
                "LEFT JOIN channel_members o ON o.channel_id = c.id "
                "AND c.type = 'direct' AND o.user_id <> m.user_id "
                "LEFT JOIN users u ON u.id = o.user_id "
                "WHERE m.user_id = %s AND COALESCE(m.hidden, FALSE) = FALSE ORDER BY c.id",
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

            cur.execute(
                "SELECT 1 FROM channel_members WHERE channel_id = %s AND user_id = %s",
                (channel_id, user["sub"]),
            )
            if not cur.fetchone():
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


class DirectCreate(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=32)]


@router.post("/direct")
def open_direct_channel(payload: DirectCreate, response: Response, user: dict = Depends(get_current_user)):
    me_id = int(user["sub"])
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username = %s", (payload.username,))
            target = cur.fetchone()
            if not target:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
            other_id = target[0]
            if other_id == me_id:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot open a direct chat with yourself")

            key = f"{min(me_id, other_id)}:{max(me_id, other_id)}"
            cur.execute(
                "INSERT INTO channels (type, direct_key, created_by) "
                "VALUES ('direct', %s, %s) "
                "ON CONFLICT (direct_key) DO NOTHING RETURNING id",
                (key, me_id),
            )
            row = cur.fetchone()
            if row:
                channel_id = row[0]
                cur.execute(
                    "INSERT INTO channel_members (channel_id, user_id) VALUES (%s, %s), (%s, %s)",
                    (channel_id, me_id, channel_id, other_id),
                )
                response.status_code = status.HTTP_201_CREATED
            else:
                cur.execute("SELECT id FROM channels WHERE direct_key = %s", (key,))
                channel_id = cur.fetchone()[0]
                cur.execute(
                    "UPDATE channel_members SET hidden = FALSE "
                    "WHERE channel_id = %s AND user_id = %s",
                    (channel_id, me_id),
                )
    return {"id": channel_id, "type": "direct", "with": payload.username}


@router.get("/{channel_id}/messages")
def list_messages(channel_id: int, limit: int = Query(default=50, ge=1, le=200), user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM channels WHERE id = %s", (channel_id,))
            if not cur.fetchone():
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Channel not found")
            cur.execute(
                "SELECT 1 FROM channel_members WHERE channel_id = %s AND user_id = %s",
                (channel_id, int(user["sub"])),
            )
            if not cur.fetchone():
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Not a member of this channel")
            cur.execute(
                "SELECT m.id, u.username, m.content, m.created_at FROM messages m "
                "JOIN users u ON u.id = m.user_id "
                "WHERE m.channel_id = %s ORDER BY m.id DESC LIMIT %s",
                (channel_id, limit),
            )
            rows = cur.fetchall()
    rows.reverse()
    return [
        {"id": r[0], "channel_id": channel_id, "username": r[1], "text": r[2], "created_at": r[3].isoformat()}
        for r in rows
    ]


@router.delete("/{channel_id}/members/me")
def leave_or_close_channel(
    channel_id: int,
    current_user: dict = Depends(get_current_user),
):
    user_id = int(current_user["sub"])
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.type
                FROM channels c
                JOIN channel_members cm ON cm.channel_id = c.id
                WHERE c.id = %s AND cm.user_id = %s
                """,
                (channel_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Channel not found or not a member")

            channel_type = row[0]

            if channel_type == "direct":
                cur.execute(
                    """
                    UPDATE channel_members
                    SET hidden = TRUE
                    WHERE channel_id = %s AND user_id = %s
                    """,
                    (channel_id, user_id),
                )
                conn.commit()
                return {"status": "hidden", "channel_id": channel_id}

            # group: if the creator leaves, the group closes for everyone
            cur.execute("SELECT created_by FROM channels WHERE id = %s", (channel_id,))
            is_creator = cur.fetchone()[0] == user_id

            if is_creator:
                cur.execute("DELETE FROM channel_members WHERE channel_id = %s", (channel_id,))
            else:
                cur.execute(
                    "DELETE FROM channel_members WHERE channel_id = %s AND user_id = %s",
                    (channel_id, user_id),
                )

            conn.commit()
            return {"status": "deleted" if is_creator else "left", "channel_id": channel_id}


@router.get("/{channel_id}/members")
def list_members(channel_id: int, user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM channel_members WHERE channel_id = %s AND user_id = %s",
                (channel_id, user["sub"]),
            )
            if not cur.fetchone():
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Not a member")
            cur.execute(
                "SELECT u.username FROM channel_members m "
                "JOIN users u ON u.id = m.user_id "
                "WHERE m.channel_id = %s ORDER BY u.username",
                (channel_id,),
            )
            rows = cur.fetchall()
    return [{"username": row[0]} for row in rows]
