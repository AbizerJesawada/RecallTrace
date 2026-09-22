import pytest

from recalltrace.reliability.failure_policy import (
    MemoryFailureCode,
    get_memory_failure_policy,
)
from recalltrace.reliability.retry import (
    MemoryRetryExhaustedError,
    UnsafeRetryOperationError,
    execute_with_retry,
)


def test_temporary_failure_succeeds_after_retries() -> None:
    attempts = 0
    delays: list[float] = []

    def operation() -> str:
        nonlocal attempts
        attempts += 1

        if attempts < 3:
            raise ConnectionError(
                "Temporary storage failure"
            )

        return "memory retrieved"

    result = execute_with_retry(
        operation=operation,
        policy=get_memory_failure_policy(
            MemoryFailureCode.STORAGE_UNAVAILABLE
        ),
        retry_on=(ConnectionError,),
        idempotent=True,
        sleep_function=delays.append,
    )

    assert result.value == "memory retrieved"
    assert result.attempts == 3
    assert result.retry_count == 2
    assert delays == [0.05, 0.10]


def test_retry_stops_after_policy_limit() -> None:
    attempts = 0
    delays: list[float] = []

    def operation() -> None:
        nonlocal attempts
        attempts += 1
        raise ConnectionError(
            "Storage remains unavailable"
        )

    with pytest.raises(
        MemoryRetryExhaustedError,
    ) as captured:
        execute_with_retry(
            operation=operation,
            policy=get_memory_failure_policy(
                MemoryFailureCode.STORAGE_UNAVAILABLE
            ),
            retry_on=(ConnectionError,),
            idempotent=True,
            sleep_function=delays.append,
        )

    assert captured.value.attempts == 3
    assert attempts == 3
    assert delays == [0.05, 0.10]


def test_unsafe_write_retry_is_rejected() -> None:
    operation_calls = 0

    def write_operation() -> str:
        nonlocal operation_calls
        operation_calls += 1
        return "written"

    with pytest.raises(
        UnsafeRetryOperationError,
        match="cannot be retried",
    ):
        execute_with_retry(
            operation=write_operation,
            policy=get_memory_failure_policy(
                MemoryFailureCode.STORAGE_UNAVAILABLE
            ),
            retry_on=(ConnectionError,),
            idempotent=False,
        )

    assert operation_calls == 0


def test_non_retryable_failure_runs_only_once() -> None:
    attempts = 0
    delays: list[float] = []

    def operation() -> None:
        nonlocal attempts
        attempts += 1
        raise LookupError("Memory not found")

    with pytest.raises(
        MemoryRetryExhaustedError,
    ) as captured:
        execute_with_retry(
            operation=operation,
            policy=get_memory_failure_policy(
                MemoryFailureCode.NOT_FOUND
            ),
            retry_on=(LookupError,),
            idempotent=True,
            sleep_function=delays.append,
        )

    assert captured.value.attempts == 1
    assert attempts == 1
    assert delays == []