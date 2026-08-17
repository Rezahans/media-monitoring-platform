from typing import List, Any
from fastapi import APIRouter, status
from app.schemas import IngestResponse
from app.services.ingest_service import bulk_ingest_mentions

router = APIRouter(prefix="/internal/mentions", tags=["Ingest"])

@router.post(
    "/bulk",
    response_model=IngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Bulk Ingest Mentions",
    description="Accepts an array of raw mention records, normalizes messy fields, and idempotently inserts them into the database."
)
async def bulk_ingest(payload: List[Any]):
    # Accept raw array of dicts (or unmarshalled JSON objects)
    dict_payload = []
    for item in payload:
        if isinstance(item, dict):
            dict_payload.append(item)
        elif hasattr(item, "model_dump"):
            dict_payload.append(item.model_dump())
        elif hasattr(item, "dict"):
            dict_payload.append(item.dict())
        else:
            dict_payload.append(dict(item))

    result = await bulk_ingest_mentions(dict_payload)
    return IngestResponse(
        status="success",
        total_received=result["total_received"],
        inserted=result["inserted"],
        duplicates_skipped=result["duplicates_skipped"],
        message=result["message"]
    )
