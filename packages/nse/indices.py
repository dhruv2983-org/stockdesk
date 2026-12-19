"""Official NSE index constituent lists (CSV), in index order."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass

import httpx

from packages.core.errors import BrokerError, NotFound

# id -> (label, csv file name)
INDICES: dict[str, tuple[str, str]] = {
    "nifty50": ("NIFTY 50", "ind_nifty50list.csv"),
    "niftynext50": ("NIFTY NEXT 50", "ind_niftynext50list.csv"),
    "nifty100": ("NIFTY 100", "ind_nifty100list.csv"),
    "nifty200": ("NIFTY 200", "ind_nifty200list.csv"),
    "nifty500": ("NIFTY 500", "ind_nifty500list.csv"),
    "niftymidcap150": ("NIFTY MIDCAP 150", "ind_niftymidcap150list.csv"),
    "niftysmallcap250": ("NIFTY SMALLCAP 250", "ind_niftysmallcap250list.csv"),
    "niftybank": ("NIFTY BANK", "ind_niftybanklist.csv"),
}
SOURCES = ("https://www.niftyindices.com/IndexConstituent/", "https://nsearchives.nseindia.com/content/indices/")
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) stockdesk", "Accept": "text/csv,*/*"}


@dataclass(frozen=True)
class Constituent:
    symbol: str
    isin: str
    name: str


def parse_csv(text: str) -> list[Constituent]:
    rows = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    return [Constituent(r["Symbol"].strip(), (r.get("ISIN Code") or "").strip(), (r.get("Company Name") or "").strip())
            for r in rows if r.get("Symbol")]


async def fetch_constituents(index_id: str) -> list[Constituent]:
    if index_id not in INDICES:
        raise NotFound(f"unknown index '{index_id}'")
    fname = INDICES[index_id][1]
    last = ""
    async with httpx.AsyncClient(timeout=20, headers=HEADERS, follow_redirects=True) as c:
        for base in SOURCES:
            try:
                r = await c.get(base + fname)
                if r.status_code == 200 and "Symbol" in r.text[:300]:
                    return parse_csv(r.text)
                last = f"HTTP {r.status_code}"
            except httpx.HTTPError as e:
                last = str(e)
    raise BrokerError(f"could not download {INDICES[index_id][0]} constituents from NSE ({last})")
