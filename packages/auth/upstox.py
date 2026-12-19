from __future__ import annotations

from packages.core.config import UpstoxCfg
from packages.upstox.oauth import UpstoxOAuth, seconds_until_expiry

from .base import AuthProvider, Identity, LoginResult


class UpstoxProvider(AuthProvider):
    name = "upstox"
    label = "Upstox"

    def __init__(self, cfg: UpstoxCfg):
        self._oauth = UpstoxOAuth(cfg)

    def login_url(self, state: str) -> str:
        return self._oauth.login_url(state)

    async def complete(self, code: str) -> LoginResult:
        token = await self._oauth.exchange_code(code)
        p = await self._oauth.profile(token)
        identity = Identity(provider=self.name, provider_user_id=str(p.get("user_id", "")),
                            name=p.get("user_name") or p.get("user_id", ""), email=p.get("email", ""))
        return LoginResult(identity, token, seconds_until_expiry())
