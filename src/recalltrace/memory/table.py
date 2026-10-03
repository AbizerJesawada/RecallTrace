from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from recalltrace.database import Base


class MemoryVersionRow(Base):
    """One immutable version of a long-term memory."""

    __tablename__ = "memory_versions"

    __table_args__ = (
        UniqueConstraint(
            "memory_id",
            "branch",
            "version",
            name="uq_memory_branch_version",
        ),
        CheckConstraint(
            "branch IN ('active', 'candidate')",
            name="ck_memory_branch",
        ),
        CheckConstraint(
            "operation IN ('add', 'update', 'delete')",
            name="ck_memory_operation",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_memory_version_positive",
        ),
        Index(
            "ix_memory_lookup",
            "memory_id",
            "branch",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    memory_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    branch: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    memory_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    source: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}", server_default="{}")

    operation: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("memory_versions.id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
