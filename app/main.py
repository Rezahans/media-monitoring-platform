import sys
import asyncio

# Fix psycopg async on Windows ProactorEventLoop
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import db
from app.api import ingest, mentions, stats

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB connection and run SQL schema migrations on startup
    await db.connect()
    await db.run_migrations("migrations/001_initial_schema.sql")
    yield

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Media Monitoring Backend Service API for Ingestion, Search, and Analytics.",
    lifespan=lifespan
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(ingest.router)
app.include_router(mentions.router)
app.include_router(stats.router)

# Mount static files directory
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/", include_in_schema=False)
async def serve_dashboard():
    """Serves the interactive dashboard interface."""
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Media Monitoring Platform API is running. Go to /docs for Swagger UI."}

@app.get("/seed_mentions.json", include_in_schema=False)
async def serve_seed_json():
    """Provides access to the seed dataset for quick UI one-click ingestion."""
    seed_file = os.path.join(os.getcwd(), "seed_mentions.json")
    if os.path.exists(seed_file):
        return FileResponse(seed_file)
    return {"error": "seed_mentions.json not found on server"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=True)
