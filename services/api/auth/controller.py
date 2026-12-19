from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

from ..container import Container
from ..deps import container, current_session
from .service import Session

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/providers")
async def providers(c: Container = Depends(container)):
    return c.auth.list_providers()


@router.get("/me")
async def me(s: Session = Depends(current_session)):
    return {"user_id": s.user_id, "name": s.name, "provider": s.provider}


@router.post("/logout")
async def logout(request: Request, c: Container = Depends(container)):
    name = c.settings.session.cookie_name
    await c.auth.logout(request.cookies.get(name))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(name)
    return resp


@router.get("/{provider}/login")
async def login(provider: str, c: Container = Depends(container)):
    return RedirectResponse(await c.auth.start_login(provider))


@router.get("/{provider}/callback")
async def callback(provider: str, code: str = "", state: str = "", error: str = "",
                   c: Container = Depends(container)):
    home = c.settings.app.post_login_url
    if error or not code:                                     # user cancelled / provider error
        return RedirectResponse(f"{home}#/login?error={quote(error or 'login_failed')}")
    sid, ttl = await c.auth.complete_login(provider, code, state)
    resp = RedirectResponse(f"{home}#/home")
    cfg = c.settings.session
    resp.set_cookie(cfg.cookie_name, sid, max_age=ttl, httponly=True, samesite="lax", secure=cfg.secure)
    return resp
