from fastapi import Depends, Request

from packages.core.errors import NotAuthenticated

from .auth.service import Session
from .container import Container


def container(request: Request) -> Container:
    return request.app.state.container


async def current_session(request: Request, c: Container = Depends(container)) -> Session:
    sid = request.cookies.get(c.settings.session.cookie_name)
    session = await c.auth.resolve(sid) if sid else None
    if not session:
        raise NotAuthenticated("login required")
    return session
