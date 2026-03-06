"""
Berkelium (Bk, #97) — Adapter Pattern
PostgreSQL async connection pool + auto schema migration.
All Layer 4 healing history, attack patterns, and diagnoses are persisted here.
"""

import os
import logging
from typing import Optional

try:
    import asyncpg
    POSTGRES_AVAILABLE = True
except ImportError:
    POSTGRES_AVAILABLE = False
    logging.warning("asyncpg not installed — PostgreSQL persistence disabled.")


# ─────────────────────────────────────────────────────────────────
# Adapter Pattern
# Berkelium (Bk, #97) — wraps asyncpg pool behind a uniform interface
# ─────────────────────────────────────────────────────────────────
class BerkeliumPostgresAdapter:
    """
    Singleton + Adapter: Single async connection pool to PostgreSQL.
    Exposes execute(), fetch(), fetchrow() — hides asyncpg internals.
    """

    _instance: Optional["BerkeliumPostgresAdapter"] = None
    _pool = None

    def __new__(cls) -> "BerkeliumPostgresAdapter":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    async def connect(self) -> None:
        if not POSTGRES_AVAILABLE or self._pool:
            return
        dsn = os.getenv("POSTGRES_DSN", "postgresql://defenceuser:defencepass@localhost:5432/defencedb")
        try:
            self._pool = await asyncpg.create_pool(dsn, min_size=2, max_size=10)
            await self._run_migrations()
            logging.info("BerkeliumPostgresAdapter: Connected to PostgreSQL.")
        except Exception as e:
            logging.error(f"BerkeliumPostgresAdapter: Connection failed — {e}")
            self._pool = None

    async def _run_migrations(self) -> None:
        """Auto-creates all tables on first startup."""
        if not self._pool:
            return
        async with self._pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS attack_patterns (
                    id          SERIAL PRIMARY KEY,
                    pattern     TEXT NOT NULL UNIQUE,
                    category    VARCHAR(80),
                    risk_score  FLOAT DEFAULT 0.8,
                    source      VARCHAR(50) DEFAULT 'layer4',
                    active      BOOLEAN DEFAULT TRUE,
                    created_at  TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS healing_actions (
                    id              SERIAL PRIMARY KEY,
                    prompt_hash     VARCHAR(64),
                    attack_category VARCHAR(80),
                    blocked_at_layer INTEGER,
                    risk_score      FLOAT,
                    action_type     VARCHAR(80),
                    status          VARCHAR(20) DEFAULT 'success',
                    details         TEXT,
                    healed_at       TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS agent_config (
                    key         VARCHAR(100) PRIMARY KEY,
                    value       TEXT,
                    updated_at  TIMESTAMP DEFAULT NOW()
                );
            """)
        logging.info("BerkeliumPostgresAdapter: Schema migrations complete.")

    async def execute(self, query: str, *args) -> None:
        if not self._pool:
            return
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(query, *args)
        except Exception as e:
            logging.error(f"BerkeliumPostgresAdapter execute error: {e}")

    async def fetch(self, query: str, *args) -> list:
        if not self._pool:
            return []
        try:
            async with self._pool.acquire() as conn:
                return await conn.fetch(query, *args)
        except Exception as e:
            logging.error(f"BerkeliumPostgresAdapter fetch error: {e}")
            return []

    async def fetchrow(self, query: str, *args):
        if not self._pool:
            return None
        try:
            async with self._pool.acquire() as conn:
                return await conn.fetchrow(query, *args)
        except Exception as e:
            logging.error(f"BerkeliumPostgresAdapter fetchrow error: {e}")
            return None

    @property
    def is_connected(self) -> bool:
        return self._pool is not None
