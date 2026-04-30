import json
from time import sleep
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

settings = get_settings()
_redis: Redis | None = None


def _client() -> Redis | None:
    global _redis
    if _redis is None:
        try:
            _redis = Redis.from_url(settings.redis_url, decode_responses=True)
            _redis.ping()
        except RedisError:
            _redis = None
    return _redis


def get_json(key: str) -> dict[str, Any] | list[Any] | None:
    client = _client()
    if client is None:
        return None
    try:
        value = client.get(key)
    except RedisError:
        return None
    return json.loads(value) if value else None


def set_json(key: str, value: dict[str, Any] | list[Any], ttl_seconds: int) -> None:
    client = _client()
    if client is None:
        return
    try:
        client.setex(key, ttl_seconds, json.dumps(value))
    except RedisError:
        return


def wait_for_rate_limit_slot(key: str, min_interval_seconds: float) -> bool:
    client = _client()
    if client is None:
        return False

    lock_key = f"rate-limit:{key}"
    interval_ms = max(1, int(min_interval_seconds * 1000))

    while True:
        try:
            if client.set(lock_key, "1", nx=True, px=interval_ms):
                return True
            ttl_ms = client.pttl(lock_key)
        except RedisError:
            return False

        sleep((ttl_ms if ttl_ms > 0 else interval_ms) / 1000)
