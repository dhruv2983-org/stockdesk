from __future__ import annotations

import asyncio
from datetime import date, timedelta

from packages.core.errors import NotFound, ValidationFailed
from packages.upstox import MarketData

from ..analysis.moving_average.service import MovingAverageService
from ..auth.service import Session
from ..instruments.repository import InstrumentRepository

INTERVALS = {"1minute": 5, "30minute": 30, "day": 730}     # allowed interval -> default lookback days
MAX_DAYS = {"1minute": 30, "30minute": 90, "day": 3650}    # Upstox's per-request range limits


class StockService:
    def __init__(self, instruments: InstrumentRepository, market: MarketData, moving_average: MovingAverageService):
        self._instruments, self._market, self._ma = instruments, market, moving_average

    async def _stock(self, key: str) -> dict:
        stock = await self._instruments.get(key)
        if not stock:
            raise NotFound("unknown instrument")
        return stock

    @staticmethod
    def _with_change(q: dict) -> dict:
        prev = q.get("prev_close")
        change = None if prev in (None, 0) else round(q["ltp"] - prev, 2)
        return q | {"change": change, "change_pct": None if change is None else round(change / prev * 100, 2)}

    async def quote(self, s: Session, key: str) -> dict:
        await self._stock(key)
        return self._with_change(await self._market.quote(s.token, key))

    async def candles(self, s: Session, key: str, interval: str, days: int | None, to: date | None) -> list[dict]:
        """`to` pages backwards: bars ending on that date (omit for the latest)."""
        if interval not in INTERVALS:
            raise ValidationFailed(f"interval must be one of {sorted(INTERVALS)}")
        await self._stock(key)
        return await self._market.candles(s.token, key, interval, min(days or INTERVALS[interval], MAX_DAYS[interval]), to)

    async def detail(self, s: Session, key: str) -> dict:
        stock = await self._stock(key)
        quote, year_bars, ma = await asyncio.gather(
            self._market.quote(s.token, key),
            self._market.candles(s.token, key, "day", 365),
            self._ma.for_stock(s.token, stock))
        cutoff = str(date.today() - timedelta(days=365))
        year = [b for b in year_bars if b["time"] >= cutoff]
        return {"instrument": stock, "quote": self._with_change(quote),
                "year": {"high": max((b["high"] for b in year), default=None),
                         "low": min((b["low"] for b in year), default=None)},
                "moving_average": ma}
