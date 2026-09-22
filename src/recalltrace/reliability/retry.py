from collections.abc import Callable
from dataclasses import dataclass
from time import sleep
from typing import Generic, TypeVar

from recalltrace.reliability.failure_policy import (
    MemoryFailurePolicy,
)


ResultType = TypeVar("ResultType")


class UnsafeRetryOperationError(RuntimeError):
    """Raised when retry is requested for an unsafe operation."""


class MemoryRetryExhaustedError(RuntimeError):
    """Raised after all permitted attempts fail."""

    def __init__(
        self,
        message: str,
        *,
        attempts: int,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts


@dataclass(frozen=True, slots=True)
class MemoryRetryResult(Generic[ResultType]):
    value: ResultType
    attempts: int
    retry_count: int


def execute_with_retry(
    *,
    operation: Callable[[], ResultType],
    policy: MemoryFailurePolicy,
    retry_on: tuple[type[Exception], ...],
    idempotent: bool,
    initial_delay_seconds: float = 0.05,
    sleep_function: Callable[[float], None] = sleep,
) -> MemoryRetryResult[ResultType]:
    """Execute a safe operation with bounded retries."""

    if initial_delay_seconds < 0:
        raise ValueError(
            "initial_delay_seconds cannot be negative"
        )

    if (
        policy.retryable
        and policy.maximum_retries > 0
        and not idempotent
    ):
        raise UnsafeRetryOperationError(
            "Non-idempotent memory writes cannot be "
            "retried without an idempotency key."
        )

    allowed_retries = (
        policy.maximum_retries
        if policy.retryable and idempotent
        else 0
    )
    maximum_attempts = 1 + allowed_retries

    for attempt in range(1, maximum_attempts + 1):
        try:
            value = operation()
        except retry_on as error:
            if attempt >= maximum_attempts:
                raise MemoryRetryExhaustedError(
                    "Memory operation failed after "
                    "all permitted attempts.",
                    attempts=attempt,
                ) from error

            delay = (
                initial_delay_seconds
                * (2 ** (attempt - 1))
            )
            sleep_function(delay)
        else:
            return MemoryRetryResult(
                value=value,
                attempts=attempt,
                retry_count=attempt - 1,
            )

    raise RuntimeError("Retry loop ended unexpectedly.")