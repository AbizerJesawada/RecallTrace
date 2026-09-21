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