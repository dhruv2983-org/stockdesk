"""API service. Run standalone: uvicorn services.api.app:app"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from packages.core.config import get_settings
from packages.core.errors import AppError
from packages.core.logging import setup_logging

from .analysis.moving_average.controller import router as moving_average_router
from .auth.controller import router as auth_router
from .container import Container
from .instruments.controller import router as instruments_router
from .orders.controller import router as orders_router
from .stocks.controller import router as stocks_router
from .views.controller import router as views_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    c = Container(get_settings())
    await c.start()
    app.state.container = c
    yield
    await c.stop()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="stockdesk-api", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=s.app.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(AppError)
    async def _app_error(_: Request, e: AppError):
        return JSONResponse({"error": e.code, "message": e.message, **e.extra}, status_code=e.status)

    @app.get("/health")
    async def health():
        return {"ok": True}

    for r in (auth_router, instruments_router, views_router, moving_average_router, stocks_router, orders_router):
        app.include_router(r)
    return app


app = create_app()
