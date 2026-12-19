from fastapi import APIRouter, Depends

from ..auth.service import Session
from ..container import Container
from ..deps import container, current_session
from .schemas import AddStock, ImportIndex, Reorder, RenameView

router = APIRouter(prefix="/views", tags=["views"])


@router.get("")
async def list_views(s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.views.list(s.user_id)


@router.get("/indices")
async def indices(_: Session = Depends(current_session), c: Container = Depends(container)):
    return c.views.indices()


@router.post("/import")
async def import_index(body: ImportIndex, s: Session = Depends(current_session), c: Container = Depends(container)):
    return await c.views.import_index(s.user_id, body.index, body.name)


@router.patch("/{view_id}")
async def rename(view_id: int, body: RenameView, s: Session = Depends(current_session), c: Container = Depends(container)):
    await c.views.rename(s.user_id, view_id, body.name)
    return {"ok": True}


@router.delete("/{view_id}")
async def delete(view_id: int, s: Session = Depends(current_session), c: Container = Depends(container)):
    await c.views.delete(s.user_id, view_id)
    return {"ok": True}


@router.post("/{view_id}/stocks")
async def add_stock(view_id: int, body: AddStock, s: Session = Depends(current_session), c: Container = Depends(container)):
    await c.views.add_stock(s.user_id, view_id, body.instrument_key)
    return {"ok": True}


@router.delete("/{view_id}/stocks")
async def remove_stock(view_id: int, instrument_key: str, s: Session = Depends(current_session), c: Container = Depends(container)):
    await c.views.remove_stock(s.user_id, view_id, instrument_key)
    return {"ok": True}


@router.put("/{view_id}/order")
async def reorder(view_id: int, body: Reorder, s: Session = Depends(current_session), c: Container = Depends(container)):
    await c.views.reorder(s.user_id, view_id, body.instrument_keys)
    return {"ok": True}
