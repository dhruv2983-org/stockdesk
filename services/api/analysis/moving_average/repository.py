from __future__ import annotations

import json
from datetime import date

from packages.db import Database


class MetricsRepository:
    def __init__(self, db: Database):
        self._db = db

    async def get_many(self, keys: list[str]) -> dict[str, dict]:
        rows = await self._db.pool.fetch(
            """SELECT instrument_key, status, as_of, ma5, ma20, ma50, ma200, crosses, computed_at
               FROM ma_metrics WHERE instrument_key = ANY($1)""", keys)
        return {r["instrument_key"]: dict(r) for r in rows}

    async def save(self, key: str, status: str, as_of: date | None = None,
                   mas: dict[int, float | None] | None = None, crosses: dict | None = None) -> None:
        mas = mas or {}
        await self._db.pool.execute(
            """INSERT INTO ma_metrics (instrument_key, status, as_of, ma5, ma20, ma50, ma200, crosses, computed_at)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb, now())
               ON CONFLICT (instrument_key) DO UPDATE SET status=EXCLUDED.status, as_of=EXCLUDED.as_of,
                 ma5=EXCLUDED.ma5, ma20=EXCLUDED.ma20, ma50=EXCLUDED.ma50, ma200=EXCLUDED.ma200,
                 crosses=EXCLUDED.crosses, computed_at=now()""",
            key, status, as_of, mas.get(5), mas.get(20), mas.get(50), mas.get(200), json.dumps(crosses or {}))
