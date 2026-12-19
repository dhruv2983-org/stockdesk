from fastapi import APIRouter, Depends

from ...auth.service import Session
from ...container import Container
from ...deps import container, current_session

router = APIRouter(prefix="/analysis/moving-average", tags=["analysis"])


@router.get("/{view_id}")
async def table(view_id: int, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.moving_average.table(s, view_id)


@router.get("/{view_id}/spot")
async def spot(view_id: int, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.moving_average.spot(s, view_id)


@router.post("/{view_id}/refresh")
async def refresh(view_id: int, s: Session = Depends(current_session), c: Container = Depends(container)):
    await c.moving_average.refresh(s, view_id)
    return {"ok": True}
