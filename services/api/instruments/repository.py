from __future__ import annotations

from packages.db import Database


class InstrumentRepository:
    def __init__(self, db: Database):
        self._db = db

    async def search(self, q: str, limit: int = 15) -> list[dict]:
        rows = await self._db.pool.fetch(
            """SELECT instrument_key, symbol, name FROM instruments
               WHERE segment = 'NSE_EQ' AND (symbol ILIKE $1 OR name ILIKE $2)
               ORDER BY (symbol ILIKE $1) DESC, symbol LIMIT $3""", f"{q}%", f"%{q}%", limit)
        return [dict(r) for r in rows]

    async def get(self, key: str) -> dict | None:
        r = await self._db.pool.fetchrow(
            "SELECT instrument_key, symbol, name FROM instruments WHERE instrument_key=$1", key)
        return dict(r) if r else None

    async def match_constituents(self, isins: list[str], symbols: list[str]) -> list[dict]:
        """NSE_EQ instruments whose ISIN or symbol is in the given lists."""
        rows = await self._db.pool.fetch(
            """SELECT instrument_key, symbol, isin FROM instruments
               WHERE segment='NSE_EQ' AND (isin = ANY($1) OR symbol = ANY($2))""", isins, symbols)
        return [dict(r) for r in rows]

    async def upsert_many(self, rows: list[tuple]) -> int:
        async with self._db.pool.acquire() as con:
            await con.executemany(
                """INSERT INTO instruments (instrument_key, exchange, segment, symbol, name, isin)
                   VALUES ($1,$2,$3,$4,$5,$6)
                   ON CONFLICT (instrument_key) DO UPDATE SET
                     symbol=EXCLUDED.symbol, name=EXCLUDED.name, isin=EXCLUDED.isin""", rows)
        return len(rows)
