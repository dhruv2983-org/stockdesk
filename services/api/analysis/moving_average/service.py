"""Moving-average table for a saved view: MA5/20/50/200 + golden/death crossover recency per term.

MAs and crosses come from completed daily bars and are cached in `ma_metrics` (shared across users,
recomputed in the background when older than FRESH). Spot price is fetched live on demand.
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone

from packages.core.errors import AppError
from packages.indicators import PAIRS, last_cross, sma
from packages.upstox import MarketData

from ...auth.service import Session
from ...views.repository import ViewRepository
from ...views.service import ViewService
from .repository import MetricsRepository

log = logging.getLogger(__name__)
FRESH = timedelta(hours=6)
CONCURRENCY = 5
HISTORY_DAYS = 730      # ~500 bars: enough for MA200 and for 50/200 crosses to show up


class MovingAverageService:
    def __init__(self, views: ViewService, views_repo: ViewRepository, metrics: MetricsRepository, market: MarketData):
        self._views, self._views_repo, self._metrics, self._market = views, views_repo, metrics, market
        self._inflight: set[str] = set()
        self._tasks: set[asyncio.Task] = set()

    async def table(self, s: Session, view_id: int) -> dict:
        view = await self._views.owned(s.user_id, view_id)
        stocks = await self._views_repo.stocks(view_id)
        keys = [x["instrument_key"] for x in stocks]
        metrics = await self._metrics.get_many(keys)
        self._ensure(keys, metrics, s.token)
        rows = [self._row(i + 1, x, metrics.get(x["instrument_key"])) for i, x in enumerate(stocks)]
        pending = sum(1 for r in rows if r["status"] == "pending")
        return {"view": view, "rows": rows, "pending": pending}

    async def refresh(self, s: Session, view_id: int) -> None:
        """Force recompute for every stock in the view."""
        await self._views.owned(s.user_id, view_id)
        keys = [x["instrument_key"] for x in await self._views_repo.stocks(view_id)]
        self._ensure(keys, {}, s.token)

    async def for_stock(self, token: str, stock: dict) -> dict:
        """MA row for one stock (computed inline if missing/stale), same shape as a table row."""
        key = stock["instrument_key"]
        m = (await self._metrics.get_many([key])).get(key)
        if (m is None or self._stale(m)) and key not in self._inflight:
            self._inflight.add(key)
            await self._compute_safe(key, token)
            m = (await self._metrics.get_many([key])).get(key)
        return self._row(0, stock, m)

    async def spot(self, s: Session, view_id: int) -> dict[str, float]:
        await self._views.owned(s.user_id, view_id)
        keys = [x["instrument_key"] for x in await self._views_repo.stocks(view_id)]
        return await self._market.ltp(s.token, keys)

    # ---- internals ----
    @staticmethod
    def _row(rank: int, stock: dict, m: dict | None) -> dict:
        row = {"rank": rank, **stock}
        if m is None:
            return row | {"status": "pending", "ma": {}, "golden": {}, "death": {}, "last_cross": None}
        crosses = m["crosses"] if isinstance(m["crosses"], dict) else json.loads(m["crosses"])
        recent = [(c["bars_ago"], t, c) for t, c in crosses.items() if c]      # most recent cross across all terms
        last = min(recent, key=lambda x: x[0]) if recent else None
        golden = {t: (c["bars_ago"] if c and c["type"] == "golden" else None) for t, c in crosses.items()}
        death = {t: (c["bars_ago"] if c and c["type"] == "death" else None) for t, c in crosses.items()}
        f = lambda v: None if v is None else round(float(v), 2)  # noqa: E731
        return row | {"status": m["status"], "as_of": str(m["as_of"]) if m["as_of"] else None,
                      "ma": {"5": f(m["ma5"]), "20": f(m["ma20"]), "50": f(m["ma50"]), "200": f(m["ma200"])},
                      "golden": golden, "death": death,
                      "last_cross": None if last is None else {
                          "date": last[2]["date"], "type": last[2]["type"],
                          "pair": "/".join(map(str, PAIRS[last[1]]))}}

    @staticmethod
    def _stale(m: dict) -> bool:
        return datetime.now(timezone.utc) - m["computed_at"] > FRESH

    def _ensure(self, keys: list[str], metrics: dict[str, dict], token: str) -> None:
        todo = [k for k in keys if k not in self._inflight and (k not in metrics or self._stale(metrics[k]))]
        if not todo:
            return
        self._inflight.update(todo)
        task = asyncio.create_task(self._compute_all(todo, token))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _compute_all(self, keys: list[str], token: str) -> None:
        sem = asyncio.Semaphore(CONCURRENCY)

        async def one(key: str) -> None:
            async with sem:
                await self._compute_safe(key, token)

        await asyncio.gather(*(one(k) for k in keys))

    async def _compute_safe(self, key: str, token: str) -> None:
        try:
            await self._compute(key, token)
        except AppError as e:
            log.warning("MA compute failed for %s: %s", key, e.message)
            await self._metrics.save(key, "error")
        except Exception:
            log.exception("MA compute crashed for %s", key)
            await self._metrics.save(key, "error")
        finally:
            self._inflight.discard(key)

    async def _compute(self, key: str, token: str) -> None:
        bars = await self._market.daily_closes(token, key, HISTORY_DAYS)
        if not bars:
            await self._metrics.save(key, "error")
            return
        closes = [c for _, c in bars]
        mas = {p: (sma(closes, p)[-1] if len(closes) >= p else None) for p in (5, 20, 50, 200)}
        crosses = {term: (None if (c := last_cross(closes, f, s)) is None else
                          {"type": c.type, "bars_ago": c.bars_ago, "date": str(bars[-1 - c.bars_ago][0])})
                   for term, (f, s) in PAIRS.items()}
        await self._metrics.save(key, "ok", bars[-1][0], mas, crosses)
