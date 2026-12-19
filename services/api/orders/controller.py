from fastapi import APIRouter, Depends

from ..auth.service import Session
from ..container import Container
from ..deps import container, current_session
from .schemas import OrderRequest

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/ticket")
async def ticket(s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.orders.ticket(s)


@router.post("")
async def place(req: OrderRequest, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.orders.place(s, req)


@router.get("")
async def history(instrument_key: str, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.orders.history(s, instrument_key)
