import pytest

from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)


def test_open_text_task_needs_no_shop_fields() -> None:
    request = TaskRequest(
        task_id="upgrade-library",
        question="Which Python version does this project use?",
        evidence=(
            TaskEvidence(
                evidence_id="project-version",
                content="Python 3.11",
                kind="memory",
            ),
        ),
    )
    result = TaskResult(
        task_id=request.task_id,
        status=TaskStatus.ANSWERED,
        answer="Python 3.11",
        reason="The project memory says so.",
        used_evidence_ids=("project-version",),
        missing_information=(),
        provider="test",
    )

    assert result.answer == "Python 3.11"
    assert request.evidence[0].kind == "memory"


def test_duplicate_evidence_ids_are_rejected() -> None:
    with pytest.raises(ValueError, match="unique"):
        TaskRequest(
            task_id="duplicate",
            question="What version?",
            evidence=(
                TaskEvidence("version", "3.11", "memory"),
                TaskEvidence("version", "3.9", "fact"),
            ),
        )


def test_needs_information_must_name_the_missing_fact() -> None:
    with pytest.raises(ValueError, match="name what is missing"):
        TaskResult(
            task_id="unknown-version",
            status=TaskStatus.NEEDS_INFORMATION,
            answer=None,
            reason="Cannot decide.",
            used_evidence_ids=(),
            missing_information=(),
            provider="test",
        )


def test_answered_task_cannot_also_request_information() -> None:
    with pytest.raises(ValueError, match="cannot list"):
        TaskResult(
            task_id="conflict",
            status=TaskStatus.ANSWERED,
            answer="Yes",
            reason="Available facts support it.",
            used_evidence_ids=(),
            missing_information=("version",),
            provider="test",
        )
