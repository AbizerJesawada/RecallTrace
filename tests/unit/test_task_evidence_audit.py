import pytest

from recalltrace.decision.task_evidence_audit import audit_task_evidence
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)


def result(*used_ids: str) -> TaskResult:
    return TaskResult(
        task_id="setup",
        status=TaskStatus.ANSWERED,
        answer="Use Python 3.11",
        reason="The project record says so.",
        used_evidence_ids=used_ids,
        missing_information=(),
        provider="fake",
    )


def test_citation_is_linked_to_supplied_source_and_version() -> None:
    request = TaskRequest(
        "setup",
        "Which Python version?",
        (
            TaskEvidence(
                "project-python",
                "Python 3.11",
                "memory",
                subject="python-version",
                source_id="pyproject.toml",
                version=2,
            ),
        ),
    )

    audit = audit_task_evidence(
        request=request, result=result("project-python")
    )

    assert len(audit.cited) == 1
    assert audit.cited[0].source_id == "pyproject.toml"
    assert audit.cited[0].version == 2
    assert audit.warnings == ()


def test_stale_and_conflicting_notes_are_warnings_not_truth_claims() -> None:
    request = TaskRequest(
        "setup",
        "Which Python version?",
        (
            TaskEvidence(
                "old-note", "Python 3.9", "memory",
                subject="python-version", state="stale",
            ),
            TaskEvidence(
                "new-note", "Python 3.11", "memory",
                subject="python-version", source_id="pyproject.toml",
            ),
        ),
    )

    audit = audit_task_evidence(request=request, result=result("new-note"))

    assert {warning.kind for warning in audit.warnings} == {
        "stale", "possible_conflict"
    }
    conflict = next(
        warning for warning in audit.warnings
        if warning.kind == "possible_conflict"
    )
    assert conflict.evidence_ids == ("old-note", "new-note")
    assert conflict.subject == "python-version"


def test_different_subjects_do_not_create_a_conflict() -> None:
    request = TaskRequest(
        "setup", "Which version?",
        (
            TaskEvidence("python", "3.11", "memory", subject="python"),
            TaskEvidence("library", "5", "memory", subject="library"),
        ),
    )

    audit = audit_task_evidence(request=request, result=None)

    assert audit.warnings == ()


def test_unseen_citation_is_reported_even_for_a_fake_provider() -> None:
    request = TaskRequest("setup", "Which version?", ())

    audit = audit_task_evidence(request=request, result=result("hidden"))

    assert audit.cited == ()
    assert audit.warnings[0].kind == "unseen_citation"


@pytest.mark.parametrize(
    "evidence",
    [
        TaskEvidence("id", "content", "memory", source_id="source"),
        TaskEvidence("id", "content", "memory", version=1),
    ],
)
def test_optional_metadata_can_be_supplied(evidence: TaskEvidence) -> None:
    assert evidence.evidence_id == "id"


@pytest.mark.parametrize(
    "kwargs",
    [{"subject": "  "}, {"source_id": ""}, {"version": 0}],
)
def test_invalid_metadata_is_rejected(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        TaskEvidence("id", "content", "memory", **kwargs)
