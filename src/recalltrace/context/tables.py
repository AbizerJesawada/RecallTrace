from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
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