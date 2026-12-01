import asyncio
import json
import uuid

import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from prometheus_client import Gauge

from app.core.redis_client import get_redis
from app.core.security import decode_access_token

router = APIRouter(prefix="/ws/v1", tags=["WebSockets"])

ACTIVE_WS_CONNECTIONS = Gauge(
    "sentinelx_ws_active_connections",
    "Number of active WebSocket connections",
)

ALLOWED_CHANNELS = {"events", "incidents", "notifications", "dashboard"}


@router.websocket("/{channel}")
async def websocket_stream(
    websocket: WebSocket,
    channel: str,
    token: str = Query(...),
) -> None:
    if channel not in ALLOWED_CHANNELS:
        await websocket.close(code=4004)
        return

    try:
        payload = decode_access_token(token)
        org_id = str(uuid.UUID(payload["org"]))
        uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        await websocket.close(code=4001)
        return

    await websocket.accept()
    ACTIVE_WS_CONNECTIONS.inc()

    redis_client = await get_redis()
    pubsub = None
    if redis_client is not None:
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(f"sentinelx:ws:{org_id}:{channel}")

    try:
        await websocket.send_json(
            {
                "id": str(uuid.uuid4()),
                "type": "connection.established",
                "version": 1,
                "data": {"channel": channel, "organization_id": org_id},
            }
        )

        async def _reader() -> None:
            while True:
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_json({"type": "pong"})

        async def _pubsub_forwarder() -> None:
            if pubsub is None:
                while True:
                    await asyncio.sleep(30)
                    await websocket.send_json({"type": "heartbeat"})
            async for item in pubsub.listen():
                if item.get("type") == "message":
                    try:
                        data = json.loads(item["data"])
                        await websocket.send_json(data)
                    except Exception:
                        pass

        reader_task = asyncio.create_task(_reader())
        pub_task = asyncio.create_task(_pubsub_forwarder())
        done, pending = await asyncio.wait(
            [reader_task, pub_task], return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
    except WebSocketDisconnect:
        pass
    finally:
        ACTIVE_WS_CONNECTIONS.dec()
        if pubsub is not None:
            await pubsub.unsubscribe()
            await pubsub.aclose()
