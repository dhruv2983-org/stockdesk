"""Composition root: builds every dependency once, wires services, owns lifecycle."""
from __future__ import annotations

from packages.auth import build_providers
from packages.cache import Cache
from packages.core.config import Settings
from packages.db import Database
from packages.upstox import MarketData, OrderAPI, UpstoxHttp

from .analysis.moving_average.repository import MetricsRepository
from .analysis.moving_average.service import MovingAverageService
from .auth.repository import UserRepository
from .auth.service import AuthService
from .instruments.repository import InstrumentRepository
from .orders.repository import OrderRepository
from .orders.service import OrderService
from .stocks.service import StockService
from .views.repository import ViewRepository
from .views.service import ViewService


class Container:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.db = Database(settings.database)
        self.cache = Cache(settings.redis)
        # market data is Upstox-only for now; base URL comes from the Upstox provider config
        upstox_cfg = settings.auth.upstox
        self._http = UpstoxHttp(upstox_cfg.base_url if upstox_cfg else "https://api.upstox.com")
        self._order_http = UpstoxHttp(upstox_cfg.order_base_url if upstox_cfg else "https://api-hft.upstox.com")
        market = MarketData(self._http)

        self.instruments = InstrumentRepository(self.db)
        views_repo = ViewRepository(self.db)
        self.auth = AuthService(build_providers(settings.auth), UserRepository(self.db), self.cache)
        self.views = ViewService(views_repo, self.instruments)
        self.moving_average = MovingAverageService(self.views, views_repo, MetricsRepository(self.db), market)
        self.stocks = StockService(self.instruments, market, self.moving_average)
        self.orders = OrderService(settings.trading, OrderRepository(self.db), OrderAPI(self._order_http, self._http),
                                   self.instruments, market)

    async def start(self) -> None:
        await self.db.connect()

    async def stop(self) -> None:
        await self._http.close()
        await self._order_http.close()
        await self.cache.close()
        await self.db.close()
