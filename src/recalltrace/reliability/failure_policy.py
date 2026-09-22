from dataclasses import dataclass
from enum import Enum


class MemoryFailureCode(str, Enum):
    NOT_FOUND = "memory_not_found"
    INVALID_REQUEST = "invalid_memory_request"
    CONFLICT = "memory_conflict"
    STORAGE_UNAVAILABLE = "memory_storage_unavailable"
    OPERATION_TIMEOUT = "memory_operation_timeout"
    CORRUPTED_MEMORY = "corrupted_memory"


class RecoveryAction(str, Enum):
    REQUEST_CLARIFICATION = "request_clarification"
    REJECT_REQUEST = "reject_request"
    KEEP_ACTIVE_MEMORY = "keep_active_memory"
    RETRY_THEN_REPORT = "retry_then_report"
    QUARANTINE_AND_REVIEW = "quarantine_and_review"


@dataclass(frozen=True, slots=True)
class MemoryFailurePolicy:
    code: MemoryFailureCode
    http_status: int
    retryable: bool
    maximum_retries: int
    recovery_action: RecoveryAction
    may_guess_missing_information: bool
    public_message: str


FAILURE_POLICIES: dict[
    MemoryFailureCode,
    MemoryFailurePolicy,
] = {
    MemoryFailureCode.NOT_FOUND: MemoryFailurePolicy(
        code=MemoryFailureCode.NOT_FOUND,
        http_status=404,
        retryable=False,
        maximum_retries=0,
        recovery_action=(
            RecoveryAction.REQUEST_CLARIFICATION
        ),
        may_guess_missing_information=False,
        public_message=(
            "The requested memory was not found."
        ),
    ),
    MemoryFailureCode.INVALID_REQUEST: MemoryFailurePolicy(
        code=MemoryFailureCode.INVALID_REQUEST,
        http_status=422,
        retryable=False,
        maximum_retries=0,
        recovery_action=RecoveryAction.REJECT_REQUEST,
        may_guess_missing_information=False,
        public_message=(
            "The memory request is invalid."
        ),
    ),
    MemoryFailureCode.CONFLICT: MemoryFailurePolicy(
        code=MemoryFailureCode.CONFLICT,
        http_status=409,
        retryable=False,
        maximum_retries=0,
        recovery_action=RecoveryAction.KEEP_ACTIVE_MEMORY,
        may_guess_missing_information=False,
        public_message=(
            "The memory operation conflicts with "
            "the current state."
        ),
    ),
    MemoryFailureCode.STORAGE_UNAVAILABLE: (
        MemoryFailurePolicy(
            code=(
                MemoryFailureCode.STORAGE_UNAVAILABLE
            ),
            http_status=503,
            retryable=True,
            maximum_retries=2,
            recovery_action=(
                RecoveryAction.RETRY_THEN_REPORT
            ),
            may_guess_missing_information=False,
            public_message=(
                "Memory storage is temporarily unavailable."
            ),
        )
    ),
    MemoryFailureCode.OPERATION_TIMEOUT: (
        MemoryFailurePolicy(
            code=MemoryFailureCode.OPERATION_TIMEOUT,
            http_status=504,
            retryable=True,
            maximum_retries=1,
            recovery_action=(
                RecoveryAction.RETRY_THEN_REPORT
            ),
            may_guess_missing_information=False,
            public_message=(
                "The memory operation timed out."
            ),
        )
    ),
    MemoryFailureCode.CORRUPTED_MEMORY: MemoryFailurePolicy(
        code=MemoryFailureCode.CORRUPTED_MEMORY,
        http_status=503,
        retryable=False,
        maximum_retries=0,
        recovery_action=(
            RecoveryAction.QUARANTINE_AND_REVIEW
        ),
        may_guess_missing_information=False,
        public_message=(
            "Memory failed an integrity check and "
            "requires review."
        ),
    ),
}


def get_memory_failure_policy(
    code: MemoryFailureCode,
) -> MemoryFailurePolicy:
    """Return the required response for a memory failure."""

    return FAILURE_POLICIES[code]