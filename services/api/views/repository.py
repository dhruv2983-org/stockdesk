from __future__ import annotations

import asyncpg

from packages.core.errors import Conflict
from packages.db import Database


class ViewRepository:
    def __init__(self, db: Database):
        self._db = db

    async def list(self, user_id: int) -> list[dict]:
        rows = await self._db.pool.fetch(
            """SELECT v.id, v.name, v.source, v.created_at, count(s.*)::int AS stocks
               FROM views v LEFT JOIN view_stocks s ON s.view_id = v.id
               WHERE v.user_id = $1 GROUP BY v.id ORDER BY v.created_at""", user_id)
        return [dict(r) for r in rows]

    async def get(self, user_id: int, view_id: int) -> dict | None:
        r = await self._db.pool.fetchrow(
            "SELECT id, name, source FROM views WHERE id=$1 AND user_id=$2", view_id, user_id)
        return dict(r) if r else None

    async def create(self, user_id: int, name: str, source: str, keys: list[str]) -> int:
        async with self._db.pool.acquire() as con, con.transaction():
            try:
                vid = await con.fetchval(
                    "INSERT INTO views (user_id, name, source) VALUES ($1,$2,$3) RETURNING id",
                    user_id, name, source)
            except asyncpg.UniqueViolationError:
                raise Conflict(f"a view named '{name}' already exists") from None
            await con.executemany("INSERT INTO view_stocks (view_id, instrument_key, position) VALUES ($1,$2,$3)",
                                  [(vid, k, i + 1) for i, k in enumerate(keys)])
        return vid

    async def rename(self, view_id: int, name: str) -> None:
        try:
            await self._db.pool.execute("UPDATE views SET name=$2 WHERE id=$1", view_id, name)
        except asyncpg.UniqueViolationError:
            raise Conflict(f"a view named '{name}' already exists") from None

    async def delete(self, view_id: int) -> None:
        await self._db.pool.execute("DELETE FROM views WHERE id=$1", view_id)

    async def stocks(self, view_id: int) -> list[dict]:
        rows = await self._db.pool.fetch(
            """SELECT i.instrument_key, i.symbol, i.name FROM view_stocks s
               JOIN instruments i USING (instrument_key) WHERE s.view_id=$1 ORDER BY s.position""", view_id)
        return [dict(r) for r in rows]

    async def add_stock(self, view_id: int, key: str) -> None:
        await self._db.pool.execute(
            """INSERT INTO view_stocks (view_id, instrument_key, position)
               VALUES ($1, $2, COALESCE((SELECT max(position) FROM view_stocks WHERE view_id=$1), 0) + 1)
               ON CONFLICT DO NOTHING""", view_id, key)

    async def remove_stock(self, view_id: int, key: str) -> None:
        await self._db.pool.execute("DELETE FROM view_stocks WHERE view_id=$1 AND instrument_key=$2", view_id, key)

    async def reorder(self, view_id: int, keys: list[str]) -> None:
        async with self._db.pool.acquire() as con, con.transaction():
            await con.executemany("UPDATE view_stocks SET position=$3 WHERE view_id=$1 AND instrument_key=$2",
                                  [(view_id, k, i + 1) for i, k in enumerate(keys)])
