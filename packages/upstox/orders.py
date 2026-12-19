from __future__ import annotations

from .http import UpstoxHttp


class OrderAPI:
    """Order placement (HFT host) and account reads (data host). Callers own risk checks."""

    def __init__(self, order_http: UpstoxHttp, data_http: UpstoxHttp):
        self._orders, self._data = order_http, data_http

    async def place(self, token: str, *, instrument_key: str, side: str, quantity: int,
                    order_type: str, product: str, price: float = 0, tag: str = "stockdesk") -> str:
        data = await self._orders.post(token, "/v3/order/place", {
            "instrument_token": instrument_key, "transaction_type": side, "quantity": quantity,
            "order_type": order_type, "product": product, "validity": "DAY",
            "price": price if order_type == "LIMIT" else 0, "trigger_price": 0,
            "disclosed_quantity": 0, "is_amo": False, "tag": tag})
        return (data.get("order_ids") or [data.get("order_id")])[0]

    async def order_book(self, token: str) -> list[dict]:
        return await self._data.get(token, "/v2/order/retrieve-all")

    async def available_margin(self, token: str) -> float | None:
        data = await self._data.get(token, "/v2/user/get-funds-and-margin", segment="SEC")
        m = (data.get("equity") or {}).get("available_margin")
        return None if m is None else float(m)
