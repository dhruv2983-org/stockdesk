"""Stateless Upstox REST client: every call carries the caller's access token."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx

from packages.core.errors import BrokerError, NotAuthenticated


class UpstoxHttp:
    def __init__(self, base_url: str, timeout: float = 15.0):
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)

    async def get(self, token: str, path: str, **params) -> Any:
        return await self._request("GET", token, path, params=params or None)

    async def post(self, token: str, path: str, body: dict) -> Any:
        return await self._request("POST", token, path, json=body)

    async def _request(self, method: str, token: str, path: str, **kw) -> Any:
        for attempt in range(3):
            try:
                r = await self._client.request(method, path, headers={
                    "Authorization": f"Bearer {token}", "Accept": "application/json"}, **kw)
            except httpx.HTTPError as e:
                raise BrokerError(f"Upstox unreachable: {e}") from e
            if r.status_code == 429 and attempt < 2:      # rate limited: back off and retry
                await asyncio.sleep(1 + attempt)
                continue
            break
        if r.status_code == 401:
            raise NotAuthenticated("Upstox session expired, log in again")
        body = r.json() if r.content else {}
        if r.status_code >= 400 or body.get("status") == "error":
            errs = body.get("errors") or [{"message": r.text[:200]}]
            raise BrokerError(errs[0].get("message", "broker error"), http_status=r.status_code)
        return body.get("data", body)

    async def close(self) -> None:
        await self._client.aclose()
