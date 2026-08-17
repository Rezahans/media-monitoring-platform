from typing import Optional, List, Any
from pydantic import BaseModel, ConfigDict

# Input schema for raw bulk ingestion
class RawMentionInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    external_id: Optional[Any] = None
    source: Optional[Any] = None
    title: Optional[Any] = None
    content: Optional[Any] = None
    url: Optional[Any] = None
    author: Optional[Any] = None
    published_at: Optional[Any] = None
    engagement: Optional[Any] = None

class IngestResponse(BaseModel):
    status: str = "success"
    total_received: int
    inserted: int
    duplicates_skipped: int
    message: str

# Schema for Mention Response
class MentionResponse(BaseModel):
    id: int
    external_id: Optional[str] = None
    source: str
    source_raw: Optional[str] = None
    title: Optional[str] = None
    content: str
    url: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[str] = None
    engagement: int = 0
    created_at: Optional[str] = None

class PaginatedMentionsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[MentionResponse]

# Schema for Stats
class StatItem(BaseModel):
    key: str
    count: int

class StatsResponse(BaseModel):
    group_by: str
    total_records: int
    data: List[StatItem]
