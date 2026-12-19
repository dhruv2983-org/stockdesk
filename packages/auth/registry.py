from __future__ import annotations

from packages.core.config import AuthCfg

from .base import AuthProvider
from .upstox import UpstoxProvider


def build_providers(cfg: AuthCfg) -> dict[str, AuthProvider]:
    """Providers that have a config block. New provider: add its branch here."""
    providers: list[AuthProvider] = []
    if cfg.upstox:
        providers.append(UpstoxProvider(cfg.upstox))
    return {p.name: p for p in providers}
