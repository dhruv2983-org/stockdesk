"""Typed settings loaded from config.yaml (path override: STOCKDESK_CONFIG)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]


class AppCfg(BaseModel):
    env: str = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list[str] = Field(default_factory=list)
    web_api_base: str = "/api"      # where the web UI finds the API
    post_login_url: str = "/"       # where the API sends the browser after login


class SessionCfg(BaseModel):
    cookie_name: str = "sd_session"
    secure: bool = False            # set true behind https


class TradingCfg(BaseModel):
    mode: Literal["paper", "live"] = "paper"   # live sends REAL orders to the broker
    max_order_value: float = 50000             # INR cap per order
    max_order_qty: int = 500


class DatabaseCfg(BaseModel):
    host: str
    port: int = 5432
    name: str
    user: str
    password: str
    min_pool: int = 1
    max_pool: int = 10


class RedisCfg(BaseModel):
    url: str = "redis://localhost:6379/1"
    prefix: str = "stockdesk:"


class UpstoxCfg(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: str = "http://localhost:8000/api/auth/upstox/callback"
    base_url: str = "https://api.upstox.com"
    order_base_url: str = "https://api-hft.upstox.com"


class AuthCfg(BaseModel):
    """One optional block per login provider; a provider is offered only if configured."""
    upstox: UpstoxCfg | None = None


class Settings(BaseModel):
    app: AppCfg = AppCfg()
    session: SessionCfg = SessionCfg()
    trading: TradingCfg = TradingCfg()
    database: DatabaseCfg
    redis: RedisCfg = RedisCfg()
    auth: AuthCfg = AuthCfg()


@lru_cache
def get_settings() -> Settings:
    path = Path(os.environ.get("STOCKDESK_CONFIG", ROOT / "config.yaml"))
    return Settings.model_validate(yaml.safe_load(path.read_text()))
