-- Schema Migration: 001_initial_schema.sql
-- Description: Core schema for mentions with idempotency and search indexing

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

-- Search and filtering indexes
CREATE INDEX IF NOT EXISTS idx_mentions_published_at ON mentions (published_at DESC);
CREATE INDEX IF NOT EXISTS idx_mentions_source ON mentions (source);
CREATE INDEX IF NOT EXISTS idx_mentions_fingerprint ON mentions (fingerprint_hash);
CREATE INDEX IF NOT EXISTS idx_mentions_external_id ON mentions (external_id);
