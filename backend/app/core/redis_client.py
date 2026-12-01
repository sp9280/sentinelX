import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_redis_client: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis | None:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        try:
            client = aioredis.from_url(settings.redis_url, decode_responses=True)
            await client.ping()
            _redis_client = client
        except Exception as exc:
            logger.warning("Redis unavailable, continuing without Redis: %s", exc)
            return None
    return _redis_client


async def publish_org_event(organization_id: str, channel: str, message: dict[str, Any]) -> None:
    client = await get_redis()
    if client is None:
        return
    try:
        topic = f"sentinelx:ws:{organization_id}:{channel}"
        await client.publish(topic, json.dumps(message, default=str))
    except Exception as exc:
        logger.warning("Failed to publish Redis WS message: %s", exc)


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
