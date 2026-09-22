from typing import Any

from recalltrace.reliability.failure_policy import (
    MemoryFailureCode,
    get_memory_failure_policy,
)


def build_memory_failure_response(
    code: MemoryFailureCode,
) -> dict[str, Any]:
    """Build a safe public response from a failure policy."""

    policy = get_memory_failure_policy(code)

    return {
        "error": {
            "code": policy.code.value,
            "message": policy.public_message,
            "retryable": policy.retryable,
            "maximum_retries": policy.maximum_retries,
            "recovery_action": (
                policy.recovery_action.value
            ),
            "may_guess_missing_information": (
                policy.may_guess_missing_information
            ),
        }
    }