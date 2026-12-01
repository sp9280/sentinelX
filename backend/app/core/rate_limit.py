import time
from collections import defaultdict

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitError
from app.core.redis_client import get_redis

_in_memory_buckets: dict[str, list[float]] = defaultdict(list)


def get_client_ip(request: Request) -> str:
    settings = get_settings()
    client_host = request.client.host if request.client else "127.0.0.1"
    if client_host in settings.trusted_proxy_list:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return client_host


async def check_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    settings = get_settings()
    if settings.app_env == "test":
        # Still allow explicit rate-limit tests via in-memory if needed, or keep high
        pass

    client = await get_redis()
    if client is not None:
        try:
            redis_key = f"rl:{key}"
            count = await client.incr(redis_key)
            if count == 1:
                await client.expire(redis_key, window_seconds)
            if count > limit:
                ttl = await client.ttl(redis_key)
                raise RateLimitError(retry_after=max(ttl, 1))
            return
        except RateLimitError:
            raise
        except Exception:
            pass

    now = time.monotonic()
    cutoff = now - window_seconds
    bucket = [t for t in _in_memory_buckets[key] if t > cutoff]
    bucket.append(now)
    _in_memory_buckets[key] = bucket
    if len(bucket) > limit:
        raise RateLimitError(retry_after=window_seconds)
