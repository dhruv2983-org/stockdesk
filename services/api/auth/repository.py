from __future__ import annotations

from packages.auth import Identity
from packages.db import Database


class UserRepository:
    def __init__(self, db: Database):
        self._db = db

    async def upsert(self, i: Identity) -> int:
        return await self._db.pool.fetchval(
            """INSERT INTO users (provider, provider_user_id, name, email) VALUES ($1,$2,$3,$4)
               ON CONFLICT (provider, provider_user_id)
               DO UPDATE SET name = EXCLUDED.name, email = EXCLUDED.email, last_login_at = now()
               RETURNING id""", i.provider, i.provider_user_id, i.name, i.email)
