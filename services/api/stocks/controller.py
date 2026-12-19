from datetime import date

from fastapi import APIRouter, Depends, Query

from ..auth.service import Session
from ..container import Container
from ..deps import container, current_session

router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get("/detail")
async def detail(instrument_key: str, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.stocks.detail(s, instrument_key)


@router.get("/quote")
async def quote(instrument_key: str, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.stocks.quote(s, instrument_key)


@router.get("/candles")
async def candles(instrument_key: str, interval: str = "day", days: int | None = Query(None, ge=1, le=3650),
                  to: date | None = None, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.stocks.candles(s, instrument_key, interval, days, to)
