import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import os
from pathlib import Path
from threading import RLock
from uuid import uuid4

from recalltrace.reliability.failure_policy import (
    MemoryFailureCode,
    RecoveryAction,
)


class AuditOutcome(str, Enum):
    RECOVERED = "recovered"
    REJECTED = "rejected"
    FAILED = "failed"
    QUARANTINED = "quarantined"


class ReliabilityAuditWriteError(RuntimeError):
    """Raised when an audit event cannot be stored."""


@dataclass(frozen=True, slots=True)
class ReliabilityAuditEvent:
    event_id: str
    occurred_at: datetime
    failure_code: MemoryFailureCode
    operation: str
    recovery_action: RecoveryAction
    retry_count: int
    outcome: AuditOutcome


class ReliabilityAuditLog:
    """Append safe reliability events to a JSON Lines file."""

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self._lock = RLock()

    def record(
        self,
        *,
        failure_code: MemoryFailureCode,
        operation: str,
        recovery_action: RecoveryAction,
        retry_count: int,
        outcome: AuditOutcome,
    ) -> ReliabilityAuditEvent:
        clean_operation = operation.strip()

        if not clean_operation:
            raise ValueError("operation cannot be empty")

        if retry_count < 0:
            raise ValueError(
                "retry_count cannot be negative"
            )

        event = ReliabilityAuditEvent(
            event_id=str(uuid4()),
            occurred_at=datetime.now(timezone.utc),
            failure_code=failure_code,
            operation=clean_operation,
            recovery_action=recovery_action,
            retry_count=retry_count,
            outcome=outcome,
        )

        record = {
            "event_id": event.event_id,
            "occurred_at": event.occurred_at.isoformat(),
            "failure_code": event.failure_code.value,
            "operation": event.operation,
            "recovery_action": (
                event.recovery_action.value
            ),
            "retry_count": event.retry_count,
            "outcome": event.outcome.value,
        }

        try:
            with self._lock:
                self.file_path.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )
                with self.file_path.open(
                    "a",
                    encoding="utf-8",
                ) as audit_file:
                    audit_file.write(
                        json.dumps(record) + "\n"
                    )
        except OSError as error:
            raise ReliabilityAuditWriteError(
                "Reliability audit event could not be stored."
            ) from error

        return event


PROJECT_ROOT = Path(__file__).resolve().parents[3]
AUDIT_PATH = Path(
    os.getenv(
        "RECALLTRACE_AUDIT_PATH",
        str(PROJECT_ROOT / "data" / "reliability-audit.jsonl"),
    )
).expanduser()

reliability_audit_log = ReliabilityAuditLog(AUDIT_PATH)
