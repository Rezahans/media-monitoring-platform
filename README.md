# Media Monitoring Platform — Backend Ingestion & Analytics Service

A production-grade, lightweight backend service built with **Python (FastAPI)** and backed by **PostgreSQL**. It provides an idempotent bulk ingestion endpoint, a filtered search endpoint with pagination, and statistical aggregation endpoints.

---

## 🚀 How to Run It (From Clone to Working Endpoint)

You can run the service either using **Docker Compose** (recommended for a 1-command setup) or **Locally with a local PostgreSQL instance**.

### Option A: Running with Docker Compose (Recommended)

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd Task-People-Pixel
   ```

2. **Start the application and PostgreSQL**:
   ```bash
   docker compose up --build
   ```
   *This automatically provisions PostgreSQL 16, runs the schema migration (`001_initial_schema.sql`), and starts the FastAPI service at `http://localhost:8000`.*

3. **Verify Health & Access Docs**:
   - Interactive Swagger API Docs: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Visual Analytics Dashboard: [http://localhost:8000/](http://localhost:8000/)

---

### Option B: Running Locally

1. **Prerequisites**:
   - Python 3.10+ installed
   - PostgreSQL running locally with database `mentions_db` created

2. **Setup virtual environment & install dependencies**:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Configure Environment Variables**:
   Create a `.env` file (or export variables):
   ```env
   DATABASE_URL=postgresql://postgres:postgrespassword@localhost:5432/mentions_db
   HOST=0.0.0.0
   PORT=8000
   ```

4. **Run the Service**:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   *(Database migrations in `migrations/001_initial_schema.sql` are executed automatically upon application startup).*

5. **Run Automated Tests**:
   ```bash
   pytest -v
   ```

---

## 📡 API Endpoints Overview

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/internal/mentions/bulk` | Ingests array of messy mention records. **100% Idempotent**. |
| `GET` | `/mentions` | Search with `q` (title/content), filter by `source`, `from`/`to` date, with pagination & stable sort. |
| `GET` | `/mentions/stats?group_by=source` | Returns counts grouped by source (ordered DESC by count). |
| `GET` | `/mentions/stats?group_by=day` | Returns counts grouped by published date (`YYYY-MM-DD`). |
| `GET` | `/` | Minimal interactive UI dashboard with Chart.js charts and live search table. |
| `GET` | `/docs` | OpenAPI / Swagger interactive documentation. |

---

## 🗄️ Database Schema & Modelling Rationale

The database uses pure PostgreSQL without ORM auto-magic, defined in [migrations/001_initial_schema.sql](migrations/001_initial_schema.sql):

```sql
CREATE TABLE IF NOT EXISTS mentions (
    id SERIAL PRIMARY KEY,
    external_id VARCHAR(255),
    source VARCHAR(100) NOT NULL,
    source_raw VARCHAR(100),
    title TEXT,
    content TEXT NOT NULL,
    url TEXT,
    author VARCHAR(255),
    published_at TIMESTAMPTZ,
    engagement INTEGER DEFAULT 0,
    fingerprint_hash VARCHAR(64) UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_mentions_published_at ON mentions (published_at DESC);
CREATE INDEX IF NOT EXISTS idx_mentions_source ON mentions (source);
CREATE INDEX IF NOT EXISTS idx_mentions_fingerprint ON mentions (fingerprint_hash);
CREATE INDEX IF NOT EXISTS idx_mentions_external_id ON mentions (external_id);
```

### Why It Was Modelled This Way:
1. **Separation of `source` and `source_raw`**: Normalizes display names (e.g. `thestar` $\to$ `The Star`) while preserving the raw audit trail from the ingestion pipeline.
2. **`TIMESTAMPTZ` for `published_at`**: Handles varying timezones and standardizes all records into UTC.
3. **`fingerprint_hash VARCHAR(64) UNIQUE`**: Enables high-performance, collision-resistant idempotency and duplicate prevention at the database engine level via `ON CONFLICT (fingerprint_hash) DO NOTHING`.
4. **B-Tree Indexes**: Placed on `published_at`, `source`, and `fingerprint_hash` to ensure fast search range filtering and sorting.

---

## 🔍 Duplicate-Detection Rule & Rationale

Real-world media monitoring data is inherently messy: the same article may arrive with slight title casing differences, different scrape times, or missing fields.

### The Rule:
We compute a **deterministic SHA-256 content fingerprint**:
1. **Web Articles (URL present)**: If `url` exists, we normalize the URL (stripping fragments, trailing slashes, and downcasing scheme/host) and hash `URL:<normalized_url>`. Two articles sharing the canonical URL represent the exact same web publication.
2. **Social Media & URL-less Mentions**: When `url` is missing, we hash `CONTENT:<normalized_source>:<title_or_content_prefix>:<published_date>`.

### Ingestion & Idempotency Strategy:
- **Intra-batch Deduplication**: If multiple identical records exist in the same JSON payload, only the first record is processed.
- **Database Upsert/Conflict Resolution**: Ingestion uses `ON CONFLICT (fingerprint_hash) DO NOTHING`. Posting the exact same file multiple times inserts 0 new rows and skips all duplicates.

---

## 🧹 Messy Data Cleaning Pipeline

The ingestion pipeline (`app/services/cleaner.py`) handles:
- **XSS & HTML Injection Defense**: Uses `BeautifulSoup` to strip `<script>`, `<style>`, and `<noscript>` elements (e.g., `<script>alert(1)</script>`), unescapes HTML entities (`&quot;`, `&nbsp;`), and strips all HTML tags into clean text.
- **Multi-Format Date Resolution**: Correctly parses ISO 8601 strings (`2026-08-10T08:15:00Z`), strings with timezone offsets (`+08:00`), space-separated datetimes, integer Unix timestamps (`1786435200`), slash-formatted dates (`11/08/2026`), and `null` values.
- **String Numbers & Formatting**: Normalizes strings with commas (e.g. `"1,204"` $\to$ `1204`).
- **Source Normalization**: Canonical mapping for casing and whitespace (e.g., `"malaysiakini "` $\to$ `"Malaysiakini"`).

---

## 💡 Assumptions Made

1. **Locale for ambiguous slash dates (`11/08/2026`)**: Assumed `dayfirst=True` (Day/Month/Year), standard for Malaysia (`MY`) and Indonesia (`ID`) media monitoring sources.
2. **Social Posts with Missing Titles**: Tweets and Instagram posts frequently lack explicit title fields. `title` is allowed to be `null`, while search queries check both `title` and `content`.
3. **Duplicate Handling on Existing Records**: Kept the first ingested mention record intact when duplicates arrive (`DO NOTHING`).

---

## ⚖️ Trade-offs Knowingly Accepted

1. **Raw SQL over ORM (SQLAlchemy / Tortoise)**:
   - *Trade-off*: Writing raw SQL requires manual query construction for filtering and mapping results.
   - *Why*: Directly fulfills the constraint *"No ORM auto-magic that hides your schema; we want to see the tables you designed"*, providing maximum transparency, precise query control, and zero hidden overhead.
2. **PostgreSQL Native Text Search vs. External Search Engine (Elasticsearch / Meilisearch)**:
   - *Trade-off*: ILIKE / PostgreSQL search is suitable for medium datasets but less specialized for typo tolerance.
   - *Why*: Avoids external infrastructure complexity for this slice of the system while remaining responsive with indexes.
3. **Synchronous Ingestion vs Asynchronous Queue (Celery / RabbitMQ)**:
   - *Trade-off*: Payload is processed in the HTTP request context.
   - *Why*: Keeps the architecture simple and easy to deploy/test while delivering sub-50ms response times for typical bulk batches.

---

## ⏱️ Time Spent & Session Breakdown

- **Total Time Spent**: ~3.5 hours
- **Session 1 (1.0h)**: Requirements analysis, edge case exploration on `seed_mentions.json`, and database schema design with pure SQL migration.
- **Session 2 (1.5h)**: Implementing data sanitization (HTML, dates, numbers), idempotency hashing, and FastAPI route handlers (`/internal/mentions/bulk`, `/mentions`, `/mentions/stats`).
- **Session 3 (1.0h)**: Automated test suite creation (`pytest`), interactive dashboard frontend with Chart.js, and Docker configuration.

---

## 🔮 "With another week, I would..."

1. **PostgreSQL Full-Text Search (FTS) & GIN Index**:
   - Implement `tsvector` generated columns and GIN index with English and Malay stemming dictionaries for advanced ranking (`ts_rank`) and fuzzy matching.
2. **Asynchronous Background Processing Queue**:
   - Move heavy bulk ingestion pipelines to a background task worker (e.g. Celery / ARQ / BullMQ) with streaming chunk processing for multi-gigabyte ingestion payloads.
3. **Engagement Metric Updates on Ingestion (Upsert)**:
   - Enhance the duplicate rule to update `engagement` and `last_updated_at` when a newer version of the same mention is observed, rather than silently ignoring it.
4. **Enhanced Data Pipeline Audit Logging**:
   - Add a dead-letter queue or quarantine table for records that fail validation with detailed rejection reasons.
