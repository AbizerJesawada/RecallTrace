from recalltrace.reliability.failure_policy import (
    FAILURE_POLICIES,
    MemoryFailureCode,
    RecoveryAction,
    get_memory_failure_policy,
)


def test_every_failure_code_has_a_policy() -> None:
    assert set(FAILURE_POLICIES) == set(MemoryFailureCode)

    for code in MemoryFailureCode:
        policy = get_memory_failure_policy(code)

        assert policy.code == code
        assert policy.public_message
        assert policy.may_guess_missing_information is False


def test_only_temporary_failures_are_retryable() -> None:
    storage_policy = get_memory_failure_policy(
        MemoryFailureCode.STORAGE_UNAVAILABLE
    )
    timeout_policy = get_memory_failure_policy(
        MemoryFailureCode.OPERATION_TIMEOUT
    )

    assert storage_policy.retryable is True
    assert storage_policy.maximum_retries == 2
    assert timeout_policy.retryable is True
    assert timeout_policy.maximum_retries == 1


def test_permanent_failures_are_not_retried() -> None:
    permanent_failures = (
        MemoryFailureCode.NOT_FOUND,
        MemoryFailureCode.INVALID_REQUEST,
        MemoryFailureCode.CONFLICT,
        MemoryFailureCode.CORRUPTED_MEMORY,
    )

    for code in permanent_failures:
        policy = get_memory_failure_policy(code)

        assert policy.retryable is False
        assert policy.maximum_retries == 0


def test_status_codes_and_recovery_actions_are_correct() -> None:
    expected = {
        MemoryFailureCode.NOT_FOUND: (
            404,
            RecoveryAction.REQUEST_CLARIFICATION,
        ),
        MemoryFailureCode.INVALID_REQUEST: (
            422,
            RecoveryAction.REJECT_REQUEST,
        ),
        MemoryFailureCode.CONFLICT: (
            409,
            RecoveryAction.KEEP_ACTIVE_MEMORY,
        ),
        MemoryFailureCode.STORAGE_UNAVAILABLE: (
            503,
            RecoveryAction.RETRY_THEN_REPORT,
        ),
        MemoryFailureCode.OPERATION_TIMEOUT: (
            504,
            RecoveryAction.RETRY_THEN_REPORT,
        ),
        MemoryFailureCode.CORRUPTED_MEMORY: (
            503,
            RecoveryAction.QUARANTINE_AND_REVIEW,
        ),
    }

    for code, (
        expected_status,
        expected_action,
    ) in expected.items():
        policy = get_memory_failure_policy(code)

        assert policy.http_status == expected_status
        assert policy.recovery_action == expected_action