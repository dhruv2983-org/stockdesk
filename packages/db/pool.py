from __future__ import annotations

from pathlib import Path

import asyncpg

from packages.core.config import DatabaseCfg

SCHEMA = Path(__file__).with_name("schema.sql")


class Database:
    def __init__(self, cfg: DatabaseCfg):
        self._cfg = cfg
        self.pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        c = self._cfg
        self.pool = await asyncpg.create_pool(
            host=c.host, port=c.port, user=c.user, password=c.password,
            database=c.name, min_size=c.min_pool, max_size=c.max_pool,
        )
        async with self.pool.acquire() as con:  # idempotent migration
            await con.execute(SCHEMA.read_text())

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()
