from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass

from packages.auth import AuthProvider
from packages.cache import Cache
from packages.core.errors import NotFound, ValidationFailed

from .repository import UserRepository

STATE_TTL = 600


@dataclass(frozen=True)
class Session:
    user_id: int
    name: str
    provider: str
    token: str            # the provider's access token, used for market-data calls


class AuthService:
    def __init__(self, providers: dict[str, AuthProvider], users: UserRepository, cache: Cache):
        self._providers, self._users, self._cache = providers, users, cache

    def list_providers(self) -> list[dict]:
        return [{"name": p.name, "label": p.label} for p in self._providers.values()]

    def _provider(self, name: str) -> AuthProvider:
        if name not in self._providers:
            raise NotFound(f"unknown login provider '{name}'")
        return self._providers[name]

    async def start_login(self, provider: str) -> str:
        p = self._provider(provider)
        state = secrets.token_urlsafe(24)
        await self._cache.set(f"oauth_state:{state}", provider, ttl=STATE_TTL)   # CSRF guard
        return p.login_url(state)

    async def complete_login(self, provider: str, code: str, state: str) -> tuple[str, int]:
        """-> (session id, ttl seconds)."""
        p = self._provider(provider)
        if not state or await self._cache.get(f"oauth_state:{state}") != provider:
            raise ValidationFailed("invalid or expired login state")
        await self._cache.delete(f"oauth_state:{state}")
        result = await p.complete(code)
        user_id = await self._users.upsert(result.identity)
        sid = secrets.token_urlsafe(32)
        session = Session(user_id, result.identity.name, provider, result.access_token)
        await self._cache.set(f"session:{sid}", json.dumps(asdict(session)), ttl=result.ttl_seconds)
        return sid, result.ttl_seconds

    async def resolve(self, sid: str) -> Session | None:
        raw = await self._cache.get(f"session:{sid}")
        return Session(**json.loads(raw)) if raw else None

    async def logout(self, sid: str | None) -> None:
        if sid:
            await self._cache.delete(f"session:{sid}")

