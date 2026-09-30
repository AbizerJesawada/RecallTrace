import pytest

from recalltrace.decision.task_memory_change import (
    InvalidTaskMemoryChangeError,
    TaskMemoryChange,
    preview_task_memory_change,
)
from recalltrace.decision.task_models import TaskEvidence, TaskRequest


def make_request() -> TaskRequest:
    return TaskRequest(
        task_id="library-task",
        question="Can this project use NovaLib 5?",
        evidence=(
            TaskEvidence("python-version", "Python 3.11", "memory"),
            TaskEvidence("library-rule", "Requires Python 3.11", "fact"),
        ),
    )


def test_update_is_only_a_preview() -> None:
    original = make_request()
    changed = preview_task_memory_change(
        request=original,
        change=TaskMemoryChange(
            operation="update",
            target_evidence_id="python-version",
            proposed_content="Python 3.9",
        ),
    )

    assert original.evidence[0].content == "Python 3.11"
    assert changed.evidence[0].content == "Python 3.9"
    assert changed.evidence[1] == original.evidence[1]


def test_delete_removes_only_target_from_preview() -> None:
    original = make_request()
    changed = preview_task_memory_change(
        request=original,
        change=TaskMemoryChange("delete", "python-version"),
    )

    assert len(original.evidence) == 2
    assert changed.evidence == (original.evidence[1],)


def test_non_memory_fact_cannot_be_changed() -> None:
    with pytest.raises(InvalidTaskMemoryChangeError, match="memory"):
        preview_task_memory_change(
            request=make_request(),
            change=TaskMemoryChange(
                "update", "library-rule", "New rule"
            ),
        )


def test_empty_replacement_is_rejected() -> None:
    with pytest.raises(InvalidTaskMemoryChangeError, match="empty"):
        TaskMemoryChange("summarize", "python-version", "   ")
