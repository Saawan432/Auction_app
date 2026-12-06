from __future__ import annotations

import logging
import time
from collections import defaultdict
from threading import Lock
from typing import Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger("auction.redis")


class InMemoryCacheStore:
    """Thread-safe in-memory fallback when Redis is not configured or unreachable."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._kv: Dict[str, tuple] = {}
        self._counters: Dict[str, List[float]] = defaultdict(list)

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            entry = self._kv.get(key)
            if not entry:
                return None
            value, expires_at = entry
            if expires_at is not None and time.time() > expires_at:
                del self._kv[key]
                return None
            return value

    def set(self, key: str, value: str, ex: Optional[int] = None) -> None:
        with self._lock:
            expires_at = (time.time() + ex) if ex else None
            self._kv[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        with self._lock:
            self._kv.pop(key, None)

    def incr_window(self, key: str, window_seconds: int) -> int:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            timestamps = [ts for ts in self._counters[key] if ts > cutoff]
            timestamps.append(now)
            self._counters[key] = timestamps
            return len(timestamps)

    def reset_window(self, key: str) -> None:
        with self._lock:
            self._counters.pop(key, None)


class CacheClient:
    """Unified cache and rate-limit client backed by Redis with in-memory fallback."""

    def __init__(self) -> None:
        self._memory = InMemoryCacheStore()
        self._redis = None
        if settings.REDIS_URL:
            try:
                import redis

                client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=1.5)
                client.ping()
                self._redis = client
                logger.info("Connected to Redis at %s", settings.REDIS_URL)
            except Exception as exc:
                logger.warning("Redis unavailable (%s); falling back to in-memory store", exc)
                self._redis = None

    @property
    def is_redis_connected(self) -> bool:
        return self._redis is not None

    def get(self, key: str) -> Optional[str]:
        if self._redis is not None:
            try:
                return self._redis.get(key)
            except Exception:
                pass
        return self._memory.get(key)

    def set(self, key: str, value: str, ex: Optional[int] = None) -> None:
        if self._redis is not None:
            try:
                self._redis.set(key, value, ex=ex)
                return
            except Exception:
                pass
        self._memory.set(key, value, ex=ex)

    def delete(self, key: str) -> None:
        if self._redis is not None:
            try:
                self._redis.delete(key)
                return
            except Exception:
                pass
        self._memory.delete(key)

    def incr_rate_limit(self, key: str, window_seconds: int) -> int:
        if self._redis is not None:
            try:
                pipe = self._redis.pipeline()
                pipe.incr(key)
                pipe.expire(key, window_seconds)
                count, _ = pipe.execute()
                return int(count)
            except Exception:
                pass
        return self._memory.incr_window(key, window_seconds)

    def reset_rate_limit(self, key: str) -> None:
        if self._redis is not None:
            try:
                self._redis.delete(key)
                return
            except Exception:
                pass
        self._memory.reset_window(key)


cache_client = CacheClient()
