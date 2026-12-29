"""WebSocket endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.websocket("/")
async def websocket_endpoint(websocket):
    await websocket.accept()
    await websocket.send_json({"type": "connected"})
