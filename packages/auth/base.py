"""Login-provider contract. Add a provider = implement AuthProvider + register it."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Identity:
    provider: str
    provider_user_id: str
    name: str
    email: str = ""


@dataclass(frozen=True)
class LoginResult:
    identity: Identity
    access_token: str
    ttl_seconds: int            # how long the session (and token) stays valid


class AuthProvider(ABC):
    name: str       # url-safe id, e.g. "upstox"
    label: str      # shown on the login button

    @abstractmethod
    def login_url(self, state: str) -> str: ...

    @abstractmethod
    async def complete(self, code: str) -> LoginResult: ...
