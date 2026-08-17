from typing import Dict, Any, List
from fastapi import HTTPException
from app.database import db

async def get_mentions_stats(group_by: str) -> Dict[str, Any]:
    """
    Computes statistical counts using PostgreSQL native aggregations.
    - group_by=source: Grouped by normalized source, ordered by count DESC
    - group_by=day: Grouped by DATE_TRUNC('day', published_at), ordered by day ASC
    """
    group_by_lower = group_by.lower().strip()
    
    if group_by_lower == "source":
        sql = """
            SELECT 
                source AS key, 
                COUNT(*) AS count 
            FROM mentions 
            GROUP BY source 
            ORDER BY count DESC, source ASC;
        """
    elif group_by_lower == "day":
        sql = """
            SELECT 
                TO_CHAR(DATE_TRUNC('day', published_at), 'YYYY-MM-DD') AS key, 
                COUNT(*) AS count 
            FROM mentions 
            WHERE published_at IS NOT NULL 
            GROUP BY DATE_TRUNC('day', published_at) 
            ORDER BY DATE_TRUNC('day', published_at) ASC;
        """
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid group_by parameter '{group_by}'. Supported values are 'source' or 'day'."
        )

    rows = await db.fetch_all(sql)

    data: List[Dict[str, Any]] = []
    total_records = 0
    for r in rows:
        key_val = r["key"] or "Unknown"
        count_val = int(r["count"])
        total_records += count_val
        data.append({"key": str(key_val), "count": count_val})

    return {
        "group_by": group_by_lower,
        "total_records": total_records,
        "data": data
    }
