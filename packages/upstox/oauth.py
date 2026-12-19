"""Upstox OAuth2 login. Tokens expire daily at ~03:30 IST."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx

from packages.core.config import UpstoxCfg
from packages.core.errors import BrokerError

IST = timezone(timedelta(hours=5, minutes=30))


def seconds_until_expiry(now: datetime | None = None) -> int:
    now = (now or datetime.now(IST)).astimezone(IST)
    exp = now.replace(hour=3, minute=30, second=0, microsecond=0)
    if exp <= now:
        exp += timedelta(days=1)
    return max(60, int((exp - now).total_seconds()))


class UpstoxOAuth:
    def __init__(self, cfg: UpstoxCfg):
        self._cfg = cfg

    def login_url(self, state: str) -> str:
        q = {"client_id": self._cfg.client_id, "redirect_uri": self._cfg.redirect_uri,
             "response_type": "code", "state": state}
        return f"{self._cfg.base_url}/v2/login/authorization/dialog?{urlencode(q)}"

    async def exchange_code(self, code: str) -> str:
        data = {"code": code, "client_id": self._cfg.client_id, "client_secret": self._cfg.client_secret,
                "redirect_uri": self._cfg.redirect_uri, "grant_type": "authorization_code"}
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(f"{self._cfg.base_url}/v2/login/authorization/token", data=data,
                             headers={"Accept": "application/json"})
        body = r.json() if r.content else {}
        if r.status_code != 200 or "access_token" not in body:
            raise BrokerError("Upstox token exchange failed", http_status=r.status_code)
        return body["access_token"]

    async def profile(self, token: str) -> dict:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(f"{self._cfg.base_url}/v2/user/profile",
                            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        if r.status_code != 200:
            raise BrokerError("Upstox profile fetch failed", http_status=r.status_code)
        return r.json().get("data", {})
