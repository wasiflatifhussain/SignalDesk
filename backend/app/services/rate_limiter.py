from threading import Lock
from time import monotonic, sleep

from redis.exceptions import RedisError

from app.services.cache import get_redis_client

_fallback_lock = Lock()
_fallback_last_request_at: dict[str, float] = {}


def wait_for_rate_limit_slot(key: str, min_interval_seconds: float) -> None:
    """Wait until a shared rate-limit slot is available.

    Redis coordinates limits across backend workers. The in-process fallback keeps
    local development functional when Redis is unavailable.
    """
    if _wait_with_redis(key, min_interval_seconds):
        return
    _wait_in_process(key, min_interval_seconds)


def _wait_with_redis(key: str, min_interval_seconds: float) -> bool:
    client = get_redis_client()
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


def _wait_in_process(key: str, min_interval_seconds: float) -> None:
    with _fallback_lock:
        last_request_at = _fallback_last_request_at.get(key, 0.0)
        elapsed = monotonic() - last_request_at
        if elapsed < min_interval_seconds:
            sleep(min_interval_seconds - elapsed)
        _fallback_last_request_at[key] = monotonic()
