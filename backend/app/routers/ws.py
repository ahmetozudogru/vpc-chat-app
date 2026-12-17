import asyncio

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, status

from app.security import verify_access_token

router = APIRouter()
connected: set[WebSocket] = set()


async def broadcast(message: dict):
    for client in list(connected):
        try:
            await client.send_json(message)
        except (WebSocketDisconnect, RuntimeError):
            connected.discard(client)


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
