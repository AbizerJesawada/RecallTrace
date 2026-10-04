"""Two-domain reviewed lifecycle; synthetic keys and provider, not model accuracy."""

import re

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.context.summary_guard import protect_rolling_summary
from recalltrace.context.working_memory import WorkingMemoryStore
from recalltrace.database import Base
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalDecision
from recalltrace.memory.proposals import approve_proposal, create_proposal, rollback_proposal
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.memory.store import get_memory_history


class ExactFactProvider:
    def __init__(self, subject, pattern):
        self.subject, self.pattern = subject, pattern

    def evaluate(self, request):
        for item in request.evidence:
            if self.subject in item.content:
                match = re.search(self.pattern, item.content)
                if match:
                    return TaskResult(request.task_id, TaskStatus.ANSWERED, match.group(0),
                                      "Synthetic pattern lookup", (item.evidence_id,), (), "synthetic")
        return TaskResult(request.task_id, TaskStatus.NEEDS_INFORMATION, None,
                          "Relevant fact not visible", (), ("required-fact",), "synthetic")


def _key(answer):
    if answer is None:
        return {"status": "needs_information", "missing_information": ["required-fact"],
                "author": "fixture-author", "source": "independent synthetic fixture key"}
    return {"status": "answered", "answer": answer, "author": "fixture-author",
            "source": "independent synthetic fixture key"}


@pytest.mark.parametrize("subject,fact_key,old,new,pattern,query", [
    ("ORDER-003", "delivery-date", "2026-09-05", "2026-09-06", r"2026-09-\d\d", "ORDER-003 delivery date"),
    ("ATLAS", "python-version", "Python 3.11", "Python 3.12", r"Python 3\.\d+", "ATLAS Python version"),
])
def test_reviewed_add_correct_forget_restore_later_session(tmp_path, subject, fact_key, old, new, pattern, query):
    engine = create_engine(f"sqlite:///{(tmp_path / 'lifecycle.db').as_posix()}")
    Base.metadata.create_all(engine)
    provider = ExactFactProvider(subject, pattern)
    memory_id = f"{subject}-fact"
    text = lambda answer: f"{subject} fact is {answer}."
    decision = ProposalDecision(reviewer="human-fixture", reason="Checked synthetic source",
                                feedback_category="correctness")

    def proposal(operation, before, after, version=None):
        change = {"operation": operation, "memory_id": memory_id, "source": "synthetic-source"}
        if operation == "add":
            change.update(content=text(after), memory_type="fact",
                          metadata={"subject": subject, "fact_key": fact_key, "source_available": True})
        else:
            change["expected_version"] = version
            if operation == "update":
                change["content"] = text(after)
        return ProposalCreate.model_validate({
            "author": "fixture", "change": change,
            "cases": [{"task_id": f"{subject}-{operation}", "question": query,
                       "memories": [] if operation == "add" else [{"memory_id": memory_id, "version": version}],
                       "expected_baseline": _key(before), "expected_candidate": _key(after)}],
        })

    try:
        with Session(engine, expire_on_commit=False) as session:
            added = create_proposal(session, payload=proposal("add", None, old), provider=provider)
            assert added.report["review"]["status"] == "ready_for_review"
            assert added.report["active_memory_writes"] == 0
            approve_proposal(session, added.proposal_id, decision)
        # New DB session: retrieval must use approved stored version, not the old context.
        with Session(engine, expire_on_commit=False) as session:
            first = retrieve_context(session, RetrievalRequest(query=query, subject=subject, as_of="2026-10-01"))
            assert [item["version"] for item in first["evidence"]] == [1]
            corrected = create_proposal(session, payload=proposal("update", old, new, 1), provider=provider)
            assert corrected.report["review"]["status"] == "ready_for_review"
            corrected_result = approve_proposal(session, corrected.proposal_id, decision)
            assert corrected_result.audit[-1].feedback_category == "correctness"
            second = retrieve_context(session, RetrievalRequest(query=query, subject=subject, as_of="2026-10-01"))
            assert [item["version"] for item in second["evidence"]] == [2]
            assert new in second["evidence"][0]["content"]
            assert old not in second["evidence"][0]["content"]
            forgotten = create_proposal(session, payload=proposal("delete", new, None, 2), provider=provider)
            assert forgotten.report["review"]["status"] == "ready_for_review"
            approve_proposal(session, forgotten.proposal_id, decision)
            assert retrieve_context(session, RetrievalRequest(query=query, subject=subject,
                                                             as_of="2026-10-01"))["evidence"] == []
            rollback_proposal(session, forgotten.proposal_id, decision)
            restored = retrieve_context(session, RetrievalRequest(query=query, subject=subject,
                                                                  as_of="2026-10-01"))
            assert [item["version"] for item in restored["evidence"]] == [4]
            assert new in restored["evidence"][0]["content"]
            history = get_memory_history(session, memory_id)
            assert len(history) == 4  # Erasure did not occur; tombstone and history remain.
    finally:
        engine.dispose()


def test_three_summary_rounds_keep_exception_and_do_not_preserve_greeting():
    fact = "Personalized items are returnable only when defective within 30 days."
    store = WorkingMemoryStore()
    store.add_item(session_id="rounds", role="user", content=fact)
    store.add_item(session_id="rounds", role="user", content="Hello there")
    items = store.get_context("rounds")
    for round_number in range(3):
        guarded = protect_rolling_summary(model_summary=f"Summary round {round_number}.", original_items=items)
        assert fact in guarded.summary_text
        assert "Hello there" not in guarded.summary_text
        store = WorkingMemoryStore()
        store.add_item(session_id="rounds", role="assistant", content=guarded.summary_text)
        items = store.get_context("rounds")
