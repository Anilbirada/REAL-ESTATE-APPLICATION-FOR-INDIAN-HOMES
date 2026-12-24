"""
Lightweight, thread-safe in-memory TTL cache for read-heavy public endpoints.
Eliminates repeated WAN PostgreSQL round-trips on warm serverless instances.
Never used for private/authenticated user data.
"""
from threading import Lock
import time
from typing import Any, Callable, TypeVar

T = TypeVar("T")

_lock = Lock()
_store: dict[str, tuple[float, Any]] = {}


def get_cached(key: str) -> tuple[bool, Any]:
    now = time.monotonic()
    with _lock:
        entry = _store.get(key)
        if not entry:
            return False, None
        expires_at, val = entry
        if now >= expires_at:
            _store.pop(key, None)
            return False, None
        return True, val


def set_cached(key: str, value: Any, ttl_seconds: float = 60.0) -> Any:
    expires_at = time.monotonic() + ttl_seconds
    with _lock:
        if len(_store) > 512:
            # Simple eviction of expired entries to bound memory
            now = time.monotonic()
            for k in [k for k, (exp, _) in _store.items() if exp <= now]:
                _store.pop(k, None)
        _store[key] = (expires_at, value)
    return value


def cached_call(key: str, ttl_seconds: float, fn: Callable[[], T]) -> T:
    hit, val = get_cached(key)
    if hit:
        return val
    result = fn()
    set_cached(key, result, ttl_seconds)
    return result


def invalidate_prefix(prefix: str) -> None:
    with _lock:
        for k in [k for k in _store if k.startswith(prefix)]:
            _store.pop(k, None)
