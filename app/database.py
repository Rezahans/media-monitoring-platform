import os
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from app.config import settings

class PostgresDatabase:
    """
    Pure PostgreSQL async connection manager and query executor.
    Uses psycopg3 with AsyncConnectionPool and raw SQL queries.
    Strictly adheres to: 'No ORM auto-magic that hides schema'.
    """
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool: AsyncConnectionPool | None = None

    async def connect(self):
        """Initializes the async connection pool."""
        if self.pool is None:
            self.pool = AsyncConnectionPool(
                conninfo=self.database_url,
                min_size=2,
                max_size=20,
                open=False,
                kwargs={"row_factory": dict_row, "autocommit": True}
            )
            await self.pool.open()

    async def disconnect(self):
        """Closes the connection pool."""
        if self.pool:
            await self.pool.close()
            self.pool = None

    async def run_migrations(self, migration_sql_path: str = "migrations/001_initial_schema.sql"):
        """Executes the raw SQL migration file against PostgreSQL."""
        if not os.path.exists(migration_sql_path):
            return

        with open(migration_sql_path, "r", encoding="utf-8") as f:
            sql_content = f.read()

        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(sql_content)

    async def execute(self, query: str, params: tuple | list = ()) -> int:
        """Executes a single write query (INSERT, UPDATE, DELETE). Returns affected rowcount."""
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)
                return cur.rowcount

    async def fetch_one(self, query: str, params: tuple | list = ()) -> dict | None:
        """Fetches a single row as a dictionary."""
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)
                row = await cur.fetchone()
                return dict(row) if row else None

    async def fetch_all(self, query: str, params: tuple | list = ()) -> list[dict]:
        """Fetches multiple rows as dictionaries."""
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)
                rows = await cur.fetchall()
                return [dict(row) for row in rows]

    async def execute_batch(self, query: str, params_list: list[tuple]) -> int:
        """
        Executes batch insert/update with ON CONFLICT DO NOTHING.
        Returns the exact number of rows actually inserted.
        """
        if not params_list:
            return 0
        
        inserted = 0
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                for p in params_list:
                    await cur.execute(query, p)
                    if cur.rowcount > 0:
                        inserted += cur.rowcount
        return inserted

# Global PostgreSQL database instance
db = PostgresDatabase(settings.DATABASE_URL)
