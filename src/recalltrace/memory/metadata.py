"""Declared fact scope/validity, never proof of external truth or identity."""

import json
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MemoryMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str | None = Field(default=None, min_length=1, max_length=100)
    fact_key: str | None = Field(default=None, min_length=1, max_length=100)
    valid_from: date | None = None
    valid_to: date | None = None
    source_available: bool | None = None
    origin: Literal["unknown", "reported", "document", "admin"] = "unknown"
    message_ids: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def valid_interval(self):
        if self.valid_from and self.valid_to and self.valid_from > self.valid_to:
            raise ValueError("valid_from must not follow valid_to")
        if any(not value.strip() or len(value) > 100 for value in self.message_ids):
            raise ValueError("message IDs must be nonblank and bounded")
        if len(set(self.message_ids)) != len(self.message_ids):
            raise ValueError("message IDs must be unique")
        return self


def read_metadata(row) -> MemoryMetadata:
    return MemoryMetadata.model_validate(json.loads(row.metadata_json or "{}"))


def metadata_json(value: MemoryMetadata | dict | None) -> str:
    return MemoryMetadata.model_validate(value or {}).model_dump_json(exclude_defaults=True)
