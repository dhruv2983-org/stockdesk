"""Upstox public instrument master (NSE equities)."""
from __future__ import annotations

import gzip
import json

import httpx

URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"


async def download_nse_equities() -> list[tuple]:
    """-> rows of (instrument_key, exchange, segment, symbol, name, isin)."""
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.get(URL)
        r.raise_for_status()
    return [(i["instrument_key"], i["exchange"], i["segment"], i["trading_symbol"],
             i.get("name", ""), i.get("isin"))
            for i in json.loads(gzip.decompress(r.content))
            if i.get("segment") == "NSE_EQ" and i.get("instrument_type") == "EQ"]
