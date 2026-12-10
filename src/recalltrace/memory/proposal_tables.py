from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from recalltrace.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryProposalRow(Base):
    """Frozen proposal/report plus its guarded lifecycle state."""

    __tablename__ = "memory_proposals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'rolled_back')",
            name="ck_proposal_status",
        ),
    )

    proposal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    operation: Mapped[str] = mapped_column(String(20), nullable=False)
    author: Mapped[str] = mapped_column(String(100), nullable=False)
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    report_json: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    report_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    applied_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    rollback_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MemoryProposalAuditRow(Base):
    """Decision metadata; memory content stays in the proposal snapshot."""

    __tablename__ = "memory_proposal_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    proposal_id: Mapped[str] = mapped_column(
        ForeignKey("memory_proposals.proposal_id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    version_changes_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RegressionTestRow(Base):
    """Append-only human-confirmed case with frozen source lineage."""

    __tablename__ = "regression_tests"
    __table_args__ = (
        UniqueConstraint("source_proposal_id", "source_task_id", name="uq_regression_source_task"),
    )

    regression_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_proposal_id: Mapped[str] = mapped_column(
        ForeignKey("memory_proposals.proposal_id"), nullable=False
    )
    source_task_id: Mapped[str] = mapped_column(String(100), nullable=False)
    document_json: Mapped[str] = mapped_column(Text, nullable=False)
    case_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RegressionMemoryRow(Base):
    """Indexed dependency membership; verified against the frozen case on read."""

    __tablename__ = "regression_memories"

    regression_id: Mapped[str] = mapped_column(
        ForeignKey("regression_tests.regression_id"), primary_key=True
    )
    memory_id: Mapped[str] = mapped_column(String(100), primary_key=True, index=True)


class RegressionLifecycleRow(Base):
    """Append-only, hash-chained reviewer decisions; revision 1 is the capture."""

    __tablename__ = "regression_lifecycle"
    __table_args__ = (CheckConstraint("revision >= 2", name="ck_regression_revision"),)

    regression_id: Mapped[str] = mapped_column(
        ForeignKey("regression_tests.regression_id"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_json: Mapped[str] = mapped_column(Text, nullable=False)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
