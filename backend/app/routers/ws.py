import asyncio
import json

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, status

from app.db import get_db_connection
from app.security import verify_access_token

router = APIRouter()
connected: dict[WebSocket, int] = {}


def save_message(channel_id: int, user_id: int, text: str):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM channel_members WHERE channel_id = %s AND user_id = %s",
                (channel_id, user_id),
            )
            if not cur.fetchone():
                return None
            cur.execute(
                "INSERT INTO messages (user_id, channel_id, content) "
                "VALUES (%s, %s, %s) RETURNING id, created_at",
                (user_id, channel_id, text),
            )
            message_id, created_at = cur.fetchone()
            cur.execute(
                "SELECT user_id FROM channel_members WHERE channel_id = %s",
                (channel_id,),
            )
            member_ids = {row[0] for row in cur.fetchall()}
    return message_id, created_at, member_ids


async def broadcast(message: dict, member_ids: set[int]):
    for client, client_user_id in list(connected.items()):
        if client_user_id not in member_ids:
            continue
        try:
            await client.send_json(message)
        except (WebSocketDisconnect, RuntimeError):
            connected.pop(client, None)


@router.websocket("/ws")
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

    user_id = int(user["sub"])
    await websocket.send_json({"type": "ready", "username": user["username"]})
    connected[websocket] = user_id

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                channel_id = int(data["channel_id"])
                text = data["text"].strip()
            except (ValueError, KeyError, TypeError, AttributeError):
                await websocket.send_json({"type": "error", "detail": "Invalid message format"})
                continue
            if not text or len(text) > 2000:
                await websocket.send_json({"type": "error", "detail": "Text must be 1-2000 characters"})
                continue

            saved = await asyncio.to_thread(save_message, channel_id, user_id, text)
            if saved is None:
                await websocket.send_json({"type": "error", "detail": "Not a member of this channel"})
                continue

            message_id, created_at, member_ids = saved
            await broadcast(
                {
                    "type": "message",
                    "id": message_id,
                    "channel_id": channel_id,
                    "username": user["username"],
                    "text": text,
                    "created_at": created_at.isoformat(),
                },
                member_ids,
            )
    except WebSocketDisconnect:
        pass
    finally:
        connected.pop(websocket, None)
