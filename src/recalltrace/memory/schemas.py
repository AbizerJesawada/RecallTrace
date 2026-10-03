from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field
from recalltrace.memory.metadata import MemoryMetadata, read_metadata


class MemoryBranch(str, Enum):
    ACTIVE = "active"
    CANDIDATE = "candidate"


class MemoryOperation(str, Enum):
    ADD = "add"
    UPDATE = "update"
    DELETE = "delete"


class MemoryCreateRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,)

    memory_id: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1)
    memory_type: str = Field(min_length=1, max_length=50)
    source: str = Field(min_length=1, max_length=255)
    branch: MemoryBranch = MemoryBranch.ACTIVE
    metadata: MemoryMetadata | None = None


class MemoryUpdateRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,)

    content: str = Field(min_length=1)
    source: str = Field(min_length=1, max_length=255)
    memory_type: str | None = Field(default=None, min_length=1, max_length=50)
    branch: MemoryBranch = MemoryBranch.ACTIVE
    metadata: MemoryMetadata | None = None


class MemoryDeleteRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,)

    source: str = Field(min_length=1, max_length=255)
    branch: MemoryBranch = MemoryBranch.ACTIVE


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    memory_id: str
    branch: MemoryBranch
    version: int
    content: str
    memory_type: str
    source: str
    operation: MemoryOperation
    is_deleted: bool
    parent_id: int | None
    created_at: datetime

    # Exposed separately from raw storage; legacy facts remain unknown-scoped.
    metadata: MemoryMetadata = Field(default_factory=MemoryMetadata)

    @classmethod
    def from_row(cls, row):
        # SQLAlchemy's Base.metadata is schema metadata, not fact metadata.
        return cls.model_validate({**{name: getattr(row, name) for name in cls.model_fields
                                      if name != "metadata"}, "metadata": read_metadata(row)})
