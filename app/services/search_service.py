import math
from typing import Optional, Dict, Any
from app.database import db
from app.services.cleaner import parse_datetime, normalize_source

async def search_mentions(
    q: Optional[str] = None,
    source: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "published_at",
    sort_order: str = "desc"
) -> Dict[str, Any]:
    """
    Search and filter mentions in PostgreSQL with dynamic parameterized SQL queries.
    Guarantees stable sort order and pagination.
    """
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    offset = (page - 1) * page_size

    where_clauses = ["1=1"]
    params = []

    # 1. Keyword search (across title and content)
    if q and q.strip():
        search_term = f"%{q.strip()}%"
        where_clauses.append("(title ILIKE %s OR content ILIKE %s)")
        params.extend([search_term, search_term])

    # 2. Source filter (matches normalized source or raw source)
    if source and source.strip():
        normalized_src, _ = normalize_source(source.strip())
        where_clauses.append("(source ILIKE %s OR source_raw ILIKE %s)")
        params.extend([f"%{normalized_src}%", f"%{source.strip()}%"])

    # 3. Date range filter
    if from_date and from_date.strip():
        dt_from = parse_datetime(from_date)
        if dt_from:
            where_clauses.append("published_at >= %s")
            params.append(dt_from)

    if to_date and to_date.strip():
        dt_to = parse_datetime(to_date)
        if dt_to:
            where_clauses.append("published_at <= %s")
            params.append(dt_to)

    where_sql = " AND ".join(where_clauses)

    # 4. Count total matches for pagination
    count_sql = f"SELECT COUNT(*) as total FROM mentions WHERE {where_sql}"
    total_row = await db.fetch_one(count_sql, tuple(params))
    total_count = total_row["total"] if total_row else 0

    # 5. Stable sorting in PostgreSQL
    order_direction = "DESC" if sort_order.lower() == "desc" else "ASC"
    if sort_by.lower() in ("published_at", "date"):
        order_sql = f"ORDER BY published_at {order_direction} NULLS LAST, id {order_direction}"
    elif sort_by.lower() in ("engagement", "score"):
        order_sql = f"ORDER BY engagement {order_direction} NULLS LAST, id {order_direction}"
    elif sort_by.lower() in ("created_at", "id"):
        order_sql = f"ORDER BY id {order_direction}"
    else:
        order_sql = f"ORDER BY published_at {order_direction} NULLS LAST, id {order_direction}"

    # 6. Fetch paginated records
    data_sql = f"""
        SELECT 
            id, external_id, source, source_raw, title, content,
            url, author, published_at, engagement, created_at
        FROM mentions
        WHERE {where_sql}
        {order_sql}
        LIMIT %s OFFSET %s
    """
    
    data_params = list(params) + [page_size, offset]
    rows = await db.fetch_all(data_sql, tuple(data_params))

    # Format datetime outputs cleanly to ISO-8601 strings
    formatted_items = []
    for r in rows:
        item = dict(r)
        if item.get("published_at") and hasattr(item["published_at"], "isoformat"):
            item["published_at"] = item["published_at"].isoformat()
        if item.get("created_at") and hasattr(item["created_at"], "isoformat"):
            item["created_at"] = item["created_at"].isoformat()
        formatted_items.append(item)

    total_pages = math.ceil(total_count / page_size) if total_count > 0 else 1

    return {
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": formatted_items
    }
