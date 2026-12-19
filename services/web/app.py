"""Web service: serves the static dashboard only. Talks to the API over HTTP/WS from the browser.
Run standalone: uvicorn services.web.app:app --port 3000  (set app.web_api_base to the API origin)"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from packages.core.config import get_settings

STATIC = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    app = FastAPI(title="stockdesk-web")

    @app.get("/config.js")
    async def config_js():
        base = get_settings().app.web_api_base
        return PlainTextResponse(f'window.API_BASE = "{base}";', media_type="application/javascript")

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
