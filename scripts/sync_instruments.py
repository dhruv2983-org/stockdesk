"""Load the NSE equity instrument master into Postgres: python -m scripts.sync_instruments"""
import asyncio

from packages.core.config import get_settings
from packages.db import Database
from packages.upstox import download_nse_equities
from services.api.instruments.repository import InstrumentRepository


async def main() -> None:
    db = Database(get_settings().database)
    await db.connect()
    print("loaded", await InstrumentRepository(db).upsert_many(await download_nse_equities()), "instruments")
    await db.close()


asyncio.run(main())
