import json
from pathlib import Path

import pytest

from recalltrace.reliability.failure_policy import (
    MemoryFailureCode,
    RecoveryAction,
)
from recalltrace.reliability.audit import (
    AuditOutcome,
    ReliabilityAuditLog,
    ReliabilityAuditWriteError,
)


def test_audit_event_is_written_without_private_data(
    tmp_path: Path,
) -> None:
    audit_path = tmp_path / "reliability-audit.jsonl"
    audit_log = ReliabilityAuditLog(audit_path)

    event = audit_log.record(
        failure_code=(
            MemoryFailureCode.STORAGE_UNAVAILABLE
        ),
        operation="add_memory",
        recovery_action=(
            RecoveryAction.RETRY_THEN_REPORT
        ),
        retry_count=2,
        outcome=AuditOutcome.FAILED,
    )

    lines = audit_path.read_text(
        encoding="utf-8"
    ).splitlines()

    assert len(lines) == 1

    record = json.loads(lines[0])

    assert record["event_id"] == event.event_id
    assert record["failure_code"] == (
        "memory_storage_unavailable"
    )
    assert record["operation"] == "add_memory"
    assert record["retry_count"] == 2
    assert record["outcome"] == "failed"

    assert set(record) == {
        "event_id",
        "occurred_at",
        "failure_code",
        "operation",
        "recovery_action",
        "retry_count",
        "outcome",
    }


def test_audit_events_are_appended_not_replaced(
    tmp_path: Path,
) -> None:
    audit_path = tmp_path / "reliability-audit.jsonl"
    audit_log = ReliabilityAuditLog(audit_path)

    audit_log.record(
        failure_code=MemoryFailureCode.NOT_FOUND,
        operation="retrieve_memory",
        recovery_action=(
            RecoveryAction.REQUEST_CLARIFICATION
        ),
        retry_count=0,
        outcome=AuditOutcome.REJECTED,
    )
    audit_log.record(
        failure_code=(
            MemoryFailureCode.OPERATION_TIMEOUT
        ),
        operation="retrieve_memory",
        recovery_action=(
            RecoveryAction.RETRY_THEN_REPORT
        ),
        retry_count=1,
        outcome=AuditOutcome.FAILED,
    )

    lines = audit_path.read_text(
        encoding="utf-8"
    ).splitlines()

    assert len(lines) == 2

    first = json.loads(lines[0])
    second = json.loads(lines[1])

    assert first["failure_code"] == "memory_not_found"
    assert second["failure_code"] == (
        "memory_operation_timeout"
    )


def test_invalid_audit_values_are_rejected(
    tmp_path: Path,
) -> None:
    audit_path = tmp_path / "reliability-audit.jsonl"
    audit_log = ReliabilityAuditLog(audit_path)

    with pytest.raises(
        ValueError,
        match="operation cannot be empty",
    ):
        audit_log.record(
            failure_code=MemoryFailureCode.CONFLICT,
            operation="   ",
            recovery_action=(
                RecoveryAction.KEEP_ACTIVE_MEMORY
            ),
            retry_count=0,
            outcome=AuditOutcome.REJECTED,
        )

    with pytest.raises(
        ValueError,
        match="retry_count cannot be negative",
    ):
        audit_log.record(
            failure_code=MemoryFailureCode.CONFLICT,
            operation="update_memory",
            recovery_action=(
                RecoveryAction.KEEP_ACTIVE_MEMORY
            ),
            retry_count=-1,
            outcome=AuditOutcome.REJECTED,
        )

    assert audit_path.exists() is False


def test_audit_write_failure_returns_safe_error(
    tmp_path: Path,
) -> None:
    directory_path = tmp_path / "not-a-file"
    directory_path.mkdir()

    audit_log = ReliabilityAuditLog(directory_path)

    with pytest.raises(
        ReliabilityAuditWriteError,
        match=(
            "Reliability audit event could not be stored"
        ),
    ):
        audit_log.record(
            failure_code=(
                MemoryFailureCode.STORAGE_UNAVAILABLE
            ),
            operation="add_memory",
            recovery_action=(
                RecoveryAction.RETRY_THEN_REPORT
            ),
            retry_count=2,
            outcome=AuditOutcome.FAILED,
        )