"""
Californium (Cf, #98) — Singleton Pattern
Redis async client for real-time state: deduplication, counters, lockdown flag.
Falls back to an in-process fakeredis when no Redis server is reachable,
so Layer 4 deduplication and counters always work in development.
"""

import os
import logging
from typing import Optional

import redis.asyncio as aioredis

try:
    import fakeredis.aioredis as fakeredis_async
    FAKEREDIS_AVAILABLE = True
except ImportError:
    FAKEREDIS_AVAILABLE = False


# ─────────────────────────────────────────────────────────────────
# Singleton Pattern
# Californium (Cf, #98) — single Redis client instance
# ─────────────────────────────────────────────────────────────────
class CaliforniumRedisClient:
    """
    Singleton: one Redis async client shared across Layer 4.
    Used for: pattern deduplication, attack counters, lockdown flag.
    Connects to a real Redis server; silently falls back to in-process
    fakeredis when the server is unavailable (no external dependency needed).
    """

    _instance: Optional["CaliforniumRedisClient"] = None
    _client = None
    _is_fake: bool = False

    def __new__(cls) -> "CaliforniumRedisClient":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    async def connect(self) -> None:
        if self._client:
            return
        url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        try:
            client = aioredis.from_url(url, decode_responses=True)
            await client.ping()
            self._client = client
            self._is_fake = False
            logging.info("CaliforniumRedisClient: Connected to Redis server.")
        except Exception as e:
            logging.warning(
                f"CaliforniumRedisClient: Redis server unreachable ({e}). "
                f"{'Using in-process fakeredis.' if FAKEREDIS_AVAILABLE else 'Deduplication disabled.'}"
            )
            if FAKEREDIS_AVAILABLE:
                self._client = fakeredis_async.FakeRedis(decode_responses=True)
                self._is_fake = True
                logging.info("CaliforniumRedisClient: fakeredis active — full deduplication enabled.")
            else:
                self._client = None

    async def is_duplicate(self, key: str, ttl_seconds: int = 300) -> bool:
        """Returns True if this key was seen within TTL (deduplication)."""
        if not self._client:
            return False
        try:
            result = await self._client.set(key, "1", nx=True, ex=ttl_seconds)
            return result is None  # None → key already existed → duplicate
        except Exception:
            return False

    async def increment_counter(self, key: str, ttl_seconds: int = 3600) -> int:
        """Increment a counter, set TTL on first creation."""
        if not self._client:
            return 0
        try:
            val = await self._client.incr(key)
            if val == 1:
                await self._client.expire(key, ttl_seconds)
            return val
        except Exception:
            return 0

    async def get(self, key: str) -> Optional[str]:
        if not self._client:
            return None
        try:
            return await self._client.get(key)
        except Exception:
            return None

    async def set(self, key: str, value: str, ttl: int = 0) -> None:
        if not self._client:
            return
        try:
            if ttl:
                await self._client.set(key, value, ex=ttl)
            else:
                await self._client.set(key, value)
        except Exception:
            pass

    @property
    def is_connected(self) -> bool:
        return self._client is not None

    @property
    def backend(self) -> str:
        if self._client is None:
            return "none"
        return "fakeredis" if self._is_fake else "redis"
