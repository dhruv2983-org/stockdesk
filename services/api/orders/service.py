from __future__ import annotations

import logging

from packages.core.config import TradingCfg
from packages.core.errors import AppError, NotFound, RiskRejected, ValidationFailed
from packages.upstox import MarketData, OrderAPI

from ..auth.service import Session
from ..instruments.repository import InstrumentRepository
from .repository import OrderRepository
from .schemas import OrderRequest

log = logging.getLogger(__name__)


class OrderService:
    def __init__(self, cfg: TradingCfg, repo: OrderRepository, api: OrderAPI,
                 instruments: InstrumentRepository, market: MarketData):
        self._cfg, self._repo, self._api = cfg, repo, api
        self._instruments, self._market = instruments, market

    async def ticket(self, s: Session) -> dict:
        """Order-ticket context: trading mode, caps, and (live) the broker's available margin."""
        margin = None
        if self._cfg.mode == "live":
            try:
                margin = await self._api.available_margin(s.token)
            except AppError:
                log.warning("could not read available margin", exc_info=True)
        return {"mode": self._cfg.mode, "max_order_value": self._cfg.max_order_value,
                "max_order_qty": self._cfg.max_order_qty, "available_margin": margin}

    async def place(self, s: Session, req: OrderRequest) -> dict:
        stock = await self._instruments.get(req.instrument_key)
        if not stock:
            raise NotFound("unknown instrument")
        if req.order_type == "LIMIT" and req.price <= 0:
            raise ValidationFailed("a LIMIT order needs a price")
        ref = req.price if req.order_type == "LIMIT" else (await self._market.quote(s.token, req.instrument_key))["ltp"]
        self._risk_check(req, ref)

        base = dict(mode=self._cfg.mode, instrument_key=req.instrument_key, symbol=stock["symbol"],
                    side=req.side, order_type=req.order_type, product=req.product,
                    quantity=req.quantity, price=req.price)
        if self._cfg.mode == "paper":                        # simulated instant fill at the reference price
            if req.side == "SELL" and req.product == "D" and \
                    await self._repo.paper_net_quantity(s.user_id, req.instrument_key, "D") < req.quantity:
                raise RiskRejected("not enough paper holdings to sell (delivery)")
            return await self._repo.insert(s.user_id, **base, fill_price=ref, status="FILLED", message="paper fill")
        try:
            broker_id = await self._api.place(
                s.token, instrument_key=req.instrument_key, side=req.side, quantity=req.quantity,
                order_type=req.order_type, product=req.product, price=req.price)
        except AppError as e:                                # keep a record of rejected live orders
            await self._repo.insert(s.user_id, **base, status="REJECTED", message=e.message)
            raise
        return await self._repo.insert(s.user_id, **base, broker_order_id=broker_id, status="PLACED")

    def _risk_check(self, req: OrderRequest, price: float) -> None:
        if req.quantity > self._cfg.max_order_qty:
            raise RiskRejected(f"quantity exceeds the cap of {self._cfg.max_order_qty}")
        if req.quantity * price > self._cfg.max_order_value:
            raise RiskRejected(f"order value exceeds the cap of {self._cfg.max_order_value:,.0f}")
        if self._cfg.mode == "live" and not req.confirm:
            raise RiskRejected("live orders need explicit confirmation")

    async def history(self, s: Session, key: str) -> list[dict]:
        rows = await self._repo.for_instrument(s.user_id, key)
        if self._cfg.mode == "live" and any(r["broker_order_id"] for r in rows):
            try:                                             # refresh status/fill from the broker's order book
                book = {o["order_id"]: o for o in await self._api.order_book(s.token)}
            except AppError:
                return rows
            for r in rows:
                o = book.get(r["broker_order_id"])
                if o:
                    r["status"] = o.get("status", r["status"]).upper()
                    r["fill_price"] = o.get("average_price") or r["fill_price"]
                    r["message"] = o.get("status_message") or r["message"]
        return rows
