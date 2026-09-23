from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from recalltrace.database import Base


class ConversationSessionRow(Base):
    """Database record for one conversation."""

    __tablename__ = "conversation_sessions"

    __table_args__ = (
        CheckConstraint(
            "revision >= 0",
            name="ck_conversation_revision",
        ),
        CheckConstraint(
            "maximum_items >= 1",
            name="ck_conversation_maximum_items",
        ),
        CheckConstraint(
            "maximum_characters >= 1",
            name="ck_conversation_maximum_characters",
        ),
    )

    session_id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True,
    )

    revision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    maximum_items: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
    )

    maximum_characters: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=8_000,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

class ConversationMessageRow(Base):
    """One saved message or summary in a conversation."""

    __tablename__ = "conversation_messages"

    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "sequence_number",
            name="uq_conversation_message_sequence",
        ),
        CheckConstraint(
            "sequence_number >= 1",
            name="ck_conversation_message_sequence",
        ),
        CheckConstraint(
            "role IN ('system', 'user', 'assistant', 'tool')",
            name="ck_conversation_message_role",
        ),
    )

    item_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.session_id"),
        nullable=False,
    )

    sequence_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    is_summary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

class SummaryVersionRow(Base):
    """History record describing how one summary was created."""

    __tablename__ = "summary_versions"

    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "version",
            name="uq_summary_session_version",
        ),
        UniqueConstraint(
            "summary_item_id",
            name="uq_summary_item",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_summary_version_positive",
        ),
        CheckConstraint(
            "source IN ('automatic', 'manual')",
            name="ck_summary_source",
        ),
        CheckConstraint(
            "original_item_count >= 1",
            name="ck_summary_original_item_count",
        ),
        CheckConstraint(
            "original_character_count >= 0",
            name="ck_summary_original_character_count",
        ),
        CheckConstraint(
            "summary_character_count >= 0",
            name="ck_summary_character_count",
        ),
    )

    summary_version_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.session_id"),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    summary_item_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_messages.item_id"),
        nullable=False,
    )

    previous_summary_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("conversation_messages.item_id"),
        nullable=True,
    )

    archived_item_ids: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
    )

    protected_item_ids: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    model_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    original_item_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    original_character_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    summary_character_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_rolled_back: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    rolled_back_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )