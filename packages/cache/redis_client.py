"""Thin Redis wrapper that namespaces every key under the configured prefix."""
from __future__ import annotations

import redis.asyncio as aioredis

from packages.core.config import RedisCfg


class Cache:
    def __init__(self, cfg: RedisCfg):
        self._prefix = cfg.prefix
        self._r = aioredis.from_url(cfg.url, decode_responses=True)

    def _k(self, key: str) -> str:
        return f"{self._prefix}{key}"

    async def get(self, key: str) -> str | None:
        return await self._r.get(self._k(key))

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        await self._r.set(self._k(key), value, ex=ttl)

    async def delete(self, key: str) -> None:
        await self._r.delete(self._k(key))

    async def ping(self) -> bool:
        return bool(await self._r.ping())

    async def close(self) -> None:
        await self._r.aclose()
