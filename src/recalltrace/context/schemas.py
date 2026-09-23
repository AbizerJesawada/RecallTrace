from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class WorkingMemoryRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class WorkingMemoryAddRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    role: WorkingMemoryRole
    content: str = Field(min_length=1)


class WorkingMemoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_id: str
    session_id: str
    role: WorkingMemoryRole
    content: str
    created_at: datetime


class WorkingMemoryUsageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_count: int
    character_count: int
    maximum_items: int
    maximum_characters: int


class WorkingMemoryContextResponse(BaseModel):
    session_id: str
    items: list[WorkingMemoryItemResponse]
    usage: WorkingMemoryUsageResponse


class WorkingMemoryClearResponse(BaseModel):
    session_id: str
    removed_item_count: int


class ContextCompactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recent_item_count: int = Field(
        default=6,
        ge=1,
    )
    apply: bool = False


class ContextCompactionResponse(BaseModel):
    session_id: str
    applied: bool
    is_safe: bool
    summary_text: str
    included_item_ids: list[str]
    excluded_item_ids: list[str]
    protected_item_ids: list[str]
    missing_protected_item_ids: list[str]
    original_item_count: int
    selected_item_count: int
    original_character_count: int
    summary_character_count: int
    removed_item_count: int


class SummaryVersionResponse(BaseModel):
    """Information about one saved summary version."""

    model_config = ConfigDict(from_attributes=True)

    summary_version_id: str
    session_id: str
    version: int
    summary_item_id: str
    previous_summary_item_id: str | None
    archived_item_ids: list[str]
    protected_item_ids: list[str]
    source: str
    model_name: str | None
    original_item_count: int
    original_character_count: int
    summary_character_count: int
    is_rolled_back: bool
    created_at: datetime
    rolled_back_at: datetime | None


class SummaryHistoryResponse(BaseModel):
    """All saved summary versions for one conversation."""

    session_id: str
    summaries: list[SummaryVersionResponse]


class SummaryArchivedMessagesResponse(BaseModel):
    """Original messages stored behind one summary."""

    session_id: str
    version: int
    messages: list[WorkingMemoryItemResponse]


class SummaryRollbackResponse(BaseModel):
    """Result returned after rolling back a summary."""

    session_id: str
    version: int
    restored_item_count: int
    archived_summary_item_id: str