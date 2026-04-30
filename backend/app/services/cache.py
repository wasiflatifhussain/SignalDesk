import json
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

settings = get_settings()
_redis: Redis | None = None


def get_redis_client() -> Redis | None:
    global _redis
    if _redis is None:
        try:
            _redis = Redis.from_url(settings.redis_url, decode_responses=True)
            _redis.ping()
        except RedisError:
            _redis = None
    return _redis


def get_json(key: str) -> dict[str, Any] | list[Any] | None:
    client = get_redis_client()
    if client is None:
        return None
    try:
        value = client.get(key)
    except RedisError:
        return None
    return json.loads(value) if value else None


def set_json(key: str, value: dict[str, Any] | list[Any], ttl_seconds: int) -> None:
    client = get_redis_client()
    if client is None:
        return
    try:
        client.setex(key, ttl_seconds, json.dumps(value))
    except RedisError:
        return
