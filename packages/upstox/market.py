from __future__ import annotations

from datetime import date, datetime, timedelta

from .http import UpstoxHttp

LTP_CHUNK = 100
IST_OFFSET = 19800          # chart libs treat times as UTC, so intraday bars are shifted to IST wall-clock


class MarketData:
    def __init__(self, http: UpstoxHttp):
        self._http = http

    async def ltp(self, token: str, keys: list[str]) -> dict[str, float]:
        """Last traded price per instrument_key."""
        out: dict[str, float] = {}
        for i in range(0, len(keys), LTP_CHUNK):
            data = await self._http.get(token, "/v2/market-quote/ltp",
                                        instrument_key=",".join(keys[i:i + LTP_CHUNK]))
            out.update({v["instrument_token"]: v["last_price"] for v in data.values()})
        return out

    async def quote(self, token: str, key: str) -> dict:
        """Live quote: ltp, open/high/low, prev_close, volume."""
        data = await self._http.get(token, "/v2/market-quote/quotes", instrument_key=key)
        q = next(iter(data.values()))
        ohlc, ltp, net = q.get("ohlc") or {}, q["last_price"], q.get("net_change")
        return {"ltp": ltp, "open": ohlc.get("open"), "high": ohlc.get("high"), "low": ohlc.get("low"),
                "prev_close": round(ltp - net, 2) if net is not None else ohlc.get("close"),
                "volume": q.get("volume")}

    async def candles(self, token: str, key: str, interval: str, days: int, to: date | None = None) -> list[dict]:
        """OHLCV bars, oldest first, covering `days` calendar days ending on `to` (default today).
        interval: 1minute | 30minute | day. Daily bars are keyed by 'YYYY-MM-DD'; intraday by IST wall-clock
        epoch seconds. Upstox caps one request at ~1 month (1minute), ~3 months (30minute), ~10 years (day)."""
        latest = to is None
        to = to or date.today()
        data = await self._http.get(token, f"/v2/historical-candle/{key}/{interval}/{to}/{to - timedelta(days=days)}")
        raw = data.get("candles", [])
        if interval != "day" and latest:      # history excludes today; add today's intraday bars
            today = await self._http.get(token, f"/v2/historical-candle/intraday/{key}/{interval}")
            raw = today.get("candles", []) + raw
        bars: dict = {}
        for ts, o, h, l, c, v, *_ in raw:
            dt = datetime.fromisoformat(ts)
            t = str(dt.date()) if interval == "day" else int(dt.timestamp()) + IST_OFFSET
            bars[t] = {"time": t, "open": o, "high": h, "low": l, "close": c, "volume": v}
        return sorted(bars.values(), key=lambda b: str(b["time"]) if interval == "day" else b["time"])

    async def daily_closes(self, token: str, key: str, days: int = 730) -> list[tuple[date, float]]:
        """Completed daily bars as (date, close), oldest first."""
        return [(date.fromisoformat(b["time"]), float(b["close"])) for b in await self.candles(token, key, "day", days)]
