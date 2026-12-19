from typing import Literal

from pydantic import BaseModel, Field


class OrderRequest(BaseModel):
    instrument_key: str
    side: Literal["BUY", "SELL"]
    quantity: int = Field(gt=0)
    order_type: Literal["MARKET", "LIMIT"] = "MARKET"
    product: Literal["D", "I"] = "D"        # D = delivery, I = intraday
    price: float = Field(default=0, ge=0)   # required for LIMIT
    confirm: bool = False                    # must be true to send a LIVE order
