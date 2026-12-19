"""Single-process gateway: API under /api, web at /. Split later by running each app alone."""
from fastapi import FastAPI

from services.api.app import app as api_app
from services.web.app import app as web_app


async def _lifespan(_: FastAPI):
    async with api_app.router.lifespan_context(api_app):  # mounted apps don't get lifespan
        yield


app = FastAPI(title="stockdesk", lifespan=_lifespan)
app.mount("/api", api_app)
app.mount("/", web_app)
