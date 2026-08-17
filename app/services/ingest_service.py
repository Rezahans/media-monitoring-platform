from typing import List, Dict, Any
from app.database import db
from app.services.cleaner import clean_mention_record

async def bulk_ingest_mentions(raw_items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Ingests an array of raw mention records with data cleaning and idempotent deduplication.
    
    Idempotency Guarantees:
    - Intra-batch deduplication: If identical records appear in the same JSON payload, only the first is inserted.
    - Database-level deduplication: Utilizes ON CONFLICT (fingerprint_hash) DO NOTHING.
    - Calling this endpoint repeatedly with the same payload produces 0 duplicate rows.
    """
    if not raw_items:
        return {
            "total_received": 0,
            "inserted": 0,
            "duplicates_skipped": 0,
            "message": "Empty payload received."
        }

    total_received = len(raw_items)
    cleaned_records = []
    seen_in_batch = set()
    intra_batch_duplicates = 0

    for raw in raw_items:
        clean = clean_mention_record(raw)
        fp = clean["fingerprint_hash"]
        if fp in seen_in_batch:
            intra_batch_duplicates += 1
            continue
        seen_in_batch.add(fp)
        cleaned_records.append(clean)

    # SQL Insert with ON CONFLICT DO NOTHING
    insert_sql = """
        INSERT INTO mentions (
            external_id, source, source_raw, title, content,
            url, author, published_at, engagement, fingerprint_hash
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON CONFLICT (fingerprint_hash) DO NOTHING;
    """

    params_list = [
        (
            r["external_id"],
            r["source"],
            r["source_raw"],
            r["title"],
            r["content"],
            r["url"],
            r["author"],
            r["published_at"],
            r["engagement"],
            r["fingerprint_hash"]
        )
        for r in cleaned_records
    ]

    inserted_count = await db.execute_batch(insert_sql, params_list)
    total_duplicates = (len(cleaned_records) - inserted_count) + intra_batch_duplicates

    return {
        "total_received": total_received,
        "inserted": inserted_count,
        "duplicates_skipped": total_duplicates,
        "message": f"Successfully processed {total_received} mentions. {inserted_count} inserted, {total_duplicates} duplicates skipped."
    }
