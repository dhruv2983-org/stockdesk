from fastapi import APIRouter, Depends, Query

from ..container import Container
from ..deps import container, current_session

router = APIRouter(prefix="/instruments", tags=["instruments"], dependencies=[Depends(current_session)])


@router.get("/search")
async def search(q: str = Query(min_length=1), c: Container = Depends(container)):
    return await c.instruments.search(q.strip())
