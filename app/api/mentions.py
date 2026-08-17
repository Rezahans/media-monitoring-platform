from typing import Optional
from fastapi import APIRouter, Query
from app.schemas import PaginatedMentionsResponse
from app.services.search_service import search_mentions

router = APIRouter(prefix="/mentions", tags=["Mentions"])

@router.get(
    "",
    response_model=PaginatedMentionsResponse,
    summary="Search and Filter Mentions",
    description="Search mentions by keyword in title/content, filter by source and date range, with pagination and stable sorting."
)
async def list_mentions(
    q: Optional[str] = Query(None, description="Keyword search across title and content"),
    source: Optional[str] = Query(None, description="Filter by source (e.g. 'The Star', 'Twitter', 'Malaysiakini')"),
    from_date: Optional[str] = Query(None, alias="from", description="Published date lower bound (e.g. '2026-08-10')"),
    to_date: Optional[str] = Query(None, alias="to", description="Published date upper bound (e.g. '2026-08-15')"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    sort_by: str = Query("published_at", description="Sort field ('published_at', 'engagement', 'created_at')"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$", description="Sort direction ('asc' or 'desc')")
):
    result = await search_mentions(
        q=q,
        source=source,
        from_date=from_date,
        to_date=to_date,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order
    )
    return PaginatedMentionsResponse(**result)
