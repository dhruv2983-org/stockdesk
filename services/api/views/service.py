from __future__ import annotations

from packages.core.errors import NotFound, ValidationFailed
from packages.nse import INDICES, fetch_constituents

from ..instruments.repository import InstrumentRepository
from .repository import ViewRepository


class ViewService:
    def __init__(self, repo: ViewRepository, instruments: InstrumentRepository):
        self._repo, self._instruments = repo, instruments

    @staticmethod
    def indices() -> list[dict]:
        return [{"id": k, "label": v[0]} for k, v in INDICES.items()]

    async def list(self, user_id: int) -> list[dict]:
        return await self._repo.list(user_id)

    async def owned(self, user_id: int, view_id: int) -> dict:
        view = await self._repo.get(user_id, view_id)
        if not view:
            raise NotFound("view not found")
        return view

    async def import_index(self, user_id: int, index_id: str, name: str) -> dict:
        """Create a view from an NSE index; initial ranking = the index's own order."""
        cons = await fetch_constituents(index_id)
        matched = await self._instruments.match_constituents([c.isin for c in cons if c.isin], [c.symbol for c in cons])
        by_isin = {m["isin"]: m["instrument_key"] for m in matched if m["isin"]}
        by_symbol = {m["symbol"]: m["instrument_key"] for m in matched}
        keys, skipped = [], []
        for c in cons:
            key = by_isin.get(c.isin) or by_symbol.get(c.symbol)
            if key and key not in keys:
                keys.append(key)
            elif not key:
                skipped.append(c.symbol)
        if not keys:
            raise ValidationFailed("no instruments matched; run scripts/sync_instruments.py first")
        view_id = await self._repo.create(user_id, name.strip(), INDICES[index_id][0], keys)
        return {"id": view_id, "imported": len(keys), "skipped": skipped}

    async def rename(self, user_id: int, view_id: int, name: str) -> None:
        await self.owned(user_id, view_id)
        await self._repo.rename(view_id, name.strip())

    async def delete(self, user_id: int, view_id: int) -> None:
        await self.owned(user_id, view_id)
        await self._repo.delete(view_id)

    async def add_stock(self, user_id: int, view_id: int, key: str) -> None:
        await self.owned(user_id, view_id)
        if not await self._instruments.get(key):
            raise NotFound("unknown instrument")
        await self._repo.add_stock(view_id, key)

    async def remove_stock(self, user_id: int, view_id: int, key: str) -> None:
        await self.owned(user_id, view_id)
        await self._repo.remove_stock(view_id, key)

    async def reorder(self, user_id: int, view_id: int, keys: list[str]) -> None:
        await self.owned(user_id, view_id)
        current = {s["instrument_key"] for s in await self._repo.stocks(view_id)}
        if set(keys) != current or len(keys) != len(current):
            raise ValidationFailed("order must list exactly the stocks in the view")
        await self._repo.reorder(view_id, keys)
