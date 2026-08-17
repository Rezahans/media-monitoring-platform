from fastapi import APIRouter, Query
from app.schemas import StatsResponse
from app.services.stats_service import get_mentions_stats

router = APIRouter(prefix="/mentions", tags=["Stats"])

@router.get(
    "/stats",
    response_model=StatsResponse,
    summary="Get Mention Statistics",
    description="Returns aggregate counts grouped by 'source' or 'day' for dashboard charting."
)
async def get_stats(
    group_by: str = Query(..., description="Aggregation dimension: 'source' or 'day'")
):
    result = await get_mentions_stats(group_by=group_by)
    return StatsResponse(**result)
