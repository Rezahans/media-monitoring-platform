import os
from urllib.parse import urlparse, urlunparse
import anyio
import psycopg
from psycopg.rows import dict_row
from app.config import settings

class PostgresDatabase:
    """
    Pure PostgreSQL database manager and query executor.
    Uses native psycopg with raw SQL queries and thread-pool execution via anyio.
    Guarantees 100% cross-platform compatibility (Windows, Linux, Docker) without event-loop conflicts.
    Strictly adheres to: 'No ORM auto-magic that hides schema'.
    """
    def __init__(self, database_url: str):
        self.database_url = database_url

    def _sync_ensure_database_exists(self):
        """Connects to default 'postgres' database to ensure target database exists."""
        try:
            parsed = urlparse(self.database_url)
            target_db = parsed.path.lstrip("/")
            if not target_db or target_db == "postgres":
                return

            admin_url = urlunparse((
                parsed.scheme,
                parsed.netloc,
                "/postgres",
                parsed.params,
                parsed.query,
                parsed.fragment
            ))

            with psycopg.connect(admin_url, autocommit=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT 1 FROM pg_database WHERE datname = %s",
                        (target_db,)
                    )
                    exists = cur.fetchone()
                    if not exists:
                        cur.execute(f'CREATE DATABASE "{target_db}"')
        except Exception:
            pass

    def _sync_run_migrations(self, migration_sql_path: str):
        self._sync_ensure_database_exists()
        if not os.path.exists(migration_sql_path):
            return

        with open(migration_sql_path, "r", encoding="utf-8") as f:
            sql_content = f.read()

        with psycopg.connect(self.database_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(sql_content)

    def _sync_execute(self, query: str, params: tuple | list) -> int:
        with psycopg.connect(self.database_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.rowcount

    def _sync_fetch_one(self, query: str, params: tuple | list) -> dict | None:
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
                return dict(row) if row else None

    def _sync_fetch_all(self, query: str, params: tuple | list) -> list[dict]:
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    def _sync_execute_batch(self, query: str, params_list: list[tuple]) -> int:
        if not params_list:
            return 0
        inserted = 0
        with psycopg.connect(self.database_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                for p in params_list:
                    cur.execute(query, p)
                    if cur.rowcount > 0:
                        inserted += cur.rowcount
        return inserted

    async def connect(self):
        await anyio.to_thread.run_sync(self._sync_ensure_database_exists)

    async def disconnect(self):
        pass

    async def run_migrations(self, migration_sql_path: str = "migrations/001_initial_schema.sql"):
        await anyio.to_thread.run_sync(self._sync_run_migrations, migration_sql_path)

    async def execute(self, query: str, params: tuple | list = ()) -> int:
        return await anyio.to_thread.run_sync(self._sync_execute, query, params)

    async def fetch_one(self, query: str, params: tuple | list = ()) -> dict | None:
        return await anyio.to_thread.run_sync(self._sync_fetch_one, query, params)

    async def fetch_all(self, query: str, params: tuple | list = ()) -> list[dict]:
        return await anyio.to_thread.run_sync(self._sync_fetch_all, query, params)

    async def execute_batch(self, query: str, params_list: list[tuple]) -> int:
        return await anyio.to_thread.run_sync(self._sync_execute_batch, query, params_list)

# Global PostgreSQL database instance
db = PostgresDatabase(settings.DATABASE_URL)
