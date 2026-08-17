import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import db

# In-memory mock storage for testing when live DB is unavailable or isolated
class MockPostgresDB:
    def __init__(self):
        self.mentions = []
        self.next_id = 1
        self.is_postgres = True

    async def connect(self):
        pass

    async def disconnect(self):
        pass

    async def run_migrations(self, migration_sql_path: str = "migrations/001_initial_schema.sql"):
        pass

    async def execute_batch(self, query: str, params_list: list[tuple]) -> int:
        inserted = 0
        for p in params_list:
            (ext_id, src, src_raw, title, content, url, author, pub_at, eng, fp) = p
            # Check unique constraint on fingerprint_hash
            if any(m["fingerprint_hash"] == fp for m in self.mentions):
                continue # ON CONFLICT DO NOTHING
            
            record = {
                "id": self.next_id,
                "external_id": ext_id,
                "source": src,
                "source_raw": src_raw,
                "title": title,
                "content": content,
                "url": url,
                "author": author,
                "published_at": pub_at,
                "engagement": eng,
                "fingerprint_hash": fp,
                "created_at": "2026-08-17T00:00:00Z"
            }
            self.mentions.append(record)
            self.next_id += 1
            inserted += 1
        return inserted

    async def fetch_one(self, query: str, params: tuple | list = ()):
        if "COUNT(*)" in query:
            # Filter mentions matching where clause
            matching = self._filter_mentions(params)
            return {"total": len(matching)}
        return None

    async def fetch_all(self, query: str, params: tuple | list = ()):
        if "GROUP BY source" in query:
            counts = {}
            for m in self.mentions:
                s = m["source"]
                counts[s] = counts.get(s, 0) + 1
            sorted_counts = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
            return [{"key": k, "count": v} for k, v in sorted_counts]

        if "DATE_TRUNC" in query or "GROUP BY" in query:
            counts = {}
            for m in self.mentions:
                pub = m.get("published_at")
                if pub:
                    day = pub[:10]
                    counts[day] = counts.get(day, 0) + 1
            sorted_days = sorted(counts.items(), key=lambda x: x[0])
            return [{"key": k, "count": v} for k, v in sorted_days]

        # Search mentions query
        matching = self._filter_mentions(params[:-2] if len(params) >= 2 else params)
        limit = params[-2] if len(params) >= 2 else 20
        offset = params[-1] if len(params) >= 2 else 0
        return matching[offset:offset+limit]

    def _filter_mentions(self, params):
        res = list(self.mentions)
        for p in params:
            if isinstance(p, str) and p.startswith("%") and p.endswith("%"):
                term = p.strip("%").lower()
                res = [
                    m for m in res
                    if (m["title"] and term in m["title"].lower())
                    or (m["content"] and term in m["content"].lower())
                    or (m["source"] and term in m["source"].lower())
                ]
        return res

@pytest.fixture(autouse=True)
def mock_database_for_tests(monkeypatch):
    """Overrides global db instance with in-memory Postgres mock for fast, isolated test runs."""
    mock_db = MockPostgresDB()
    monkeypatch.setattr("app.database.db", mock_db)
    monkeypatch.setattr("app.services.ingest_service.db", mock_db)
    monkeypatch.setattr("app.services.search_service.db", mock_db)
    monkeypatch.setattr("app.services.stats_service.db", mock_db)
    monkeypatch.setattr("app.main.db", mock_db)
    return mock_db

@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
