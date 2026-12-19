from __future__ import annotations

from packages.db import Database


class OrderRepository:
    def __init__(self, db: Database):
        self._db = db

    async def insert(self, user_id: int, **o) -> dict:
        r = await self._db.pool.fetchrow(
            """INSERT INTO orders (user_id, mode, broker_order_id, instrument_key, symbol, side, order_type,
                 product, quantity, price, fill_price, status, message)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING *""",
            user_id, o["mode"], o.get("broker_order_id"), o["instrument_key"], o["symbol"], o["side"],
            o["order_type"], o["product"], o["quantity"], o["price"], o.get("fill_price"),
            o["status"], o.get("message", ""))
        return dict(r)

    async def for_instrument(self, user_id: int, key: str, limit: int = 30) -> list[dict]:
        rows = await self._db.pool.fetch(
            "SELECT * FROM orders WHERE user_id=$1 AND instrument_key=$2 ORDER BY created_at DESC LIMIT $3",
            user_id, key, limit)
        return [dict(r) for r in rows]

    async def paper_net_quantity(self, user_id: int, key: str, product: str) -> int:
        """Net paper position (bought - sold) for this stock and product."""
        return await self._db.pool.fetchval(
            """SELECT COALESCE(SUM(CASE WHEN side='BUY' THEN quantity ELSE -quantity END), 0)::int
               FROM orders WHERE user_id=$1 AND instrument_key=$2 AND product=$3
                 AND mode='paper' AND status='FILLED'""", user_id, key, product)
