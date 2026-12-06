"""Fixed-window rate limiter: Redis when configured (multi-instance safe), in-memory otherwise."""
from __future__ import annotations

import logging
import threading
import time

from app.core.config import get_settings
from app.core.errors import RateLimited

log = logging.getLogger(__name__)


class _MemoryBackend:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, tuple[int, float]] = {}

    def hit(self, key: str, window: int) -> tuple[int, int]:
        now = time.time()
        with self._lock:
            count, reset = self._hits.get(key, (0, now + window))
            if now >= reset:
                count, reset = 0, now + window
            count += 1
            self._hits[key] = (count, reset)
            if len(self._hits) > 50_000:
                self._hits = {k: v for k, v in self._hits.items() if v[1] > now}
            return count, int(reset - now) + 1

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class _RedisBackend:
    def __init__(self, url: str) -> None:
        import redis
        self.r = redis.Redis.from_url(url, socket_timeout=1)

    def hit(self, key: str, window: int) -> tuple[int, int]:
        k = f"rl:{key}"
        pipe = self.r.pipeline()
        pipe.incr(k)
        pipe.expire(k, window, nx=True)
        pipe.ttl(k)
        count, _, ttl = pipe.execute()
        return int(count), max(int(ttl), 1)

    def reset(self) -> None:
        for k in self.r.scan_iter("rl:*"):
            self.r.delete(k)


_backend = None


def backend():
    global _backend
    if _backend is None:
        url = get_settings().redis_url
        if url:
            try:
                b = _RedisBackend(url)
                b.r.ping()
                _backend = b
            except Exception as exc:
                log.warning("Redis unavailable for rate limiting (%s); using in-memory limiter", exc)
        if _backend is None:
            _backend = _MemoryBackend()
    return _backend


def parse(spec: str) -> tuple[int, int]:
    n, w = spec.split("/")
    return int(n), int(w)


def check(bucket: str, identity: str, spec: str) -> None:
    limit, window = parse(spec)
    count, retry = backend().hit(f"{bucket}:{identity}", window)
    if count > limit:
        raise RateLimited("Too many requests. Please try again later.", details={"retry_after": retry})
