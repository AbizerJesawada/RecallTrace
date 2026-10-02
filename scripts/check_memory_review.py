"""Exercise all six operations with synthetic rules in temporary databases."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.database import Base
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalDecision
from recalltrace.memory.proposals import approve_proposal, create_proposal, rollback_proposal
from recalltrace.memory.store import add_memory, list_current_memories


class SyntheticProvider:
    def describe_configuration(self):
        return {"model": "synthetic-version-rules", "checkpoint_digest": "demo-v1", "configuration_complete": True}

    def evaluate(self, request):
        memory = next((item for item in request.evidence if item.content.startswith("Python 3.")), None)
        if memory is None:
            return TaskResult(request.task_id, TaskStatus.NEEDS_INFORMATION, None,
                              "The Python version is missing.", (), ("python-version",), "synthetic")
        return TaskResult(request.task_id, TaskStatus.ANSWERED,
                          "Yes" if "3.11" in memory.content else "No",
                          "Applied the synthetic version rule.", (memory.evidence_id,), (), "synthetic")


def _key(answer="Yes"):
    return {"status": "answered", "answer": answer, "author": "demo-author", "source": "synthetic rule"}


def _missing():
    return {"status": "needs_information", "answer": None, "missing_information": ["python-version"],
            "author": "demo-author", "source": "synthetic rule"}


def _payload(operation):
    change = {"operation": operation, "memory_id": "python-version", "source": "synthetic reviewed demo"}
    memories = [{"memory_id": "python-version", "version": 1}]
    before, after = _key(), _key()
    if operation == "add":
        change.update(content="Python 3.11", memory_type="project")
        memories, before = [], _missing()
    else:
        change["expected_version"] = 1
    if operation in {"update", "summarize"}:
        change["content"] = "Python 3.11 (confirmed)"
    if operation == "summarize":
        change["content"] += ". Do not assume support for older versions."
        ref = {"memory_id": "exception", "version": 1}
        change["summary_sources"] = [ref]
        memories.append(ref)
    if operation in {"delete", "filter"}:
        after = _missing()
    if operation == "retrieve":
        memories[0]["visible"] = False
        before = _missing()
    return ProposalCreate.model_validate({
        "author": "demo-author", "change": change,
        "cases": [{"task_id": "library-setup", "question": "Can NovaLib 5 run?",
                   "facts": [{"evidence_id": "rule", "content": "NovaLib 5 requires version 3.11."}],
                   "memories": memories, "expected_baseline": before, "expected_candidate": after}],
    })


def run_demo() -> dict:
    results = []
    with TemporaryDirectory(prefix="recalltrace-memory-review-") as temporary:
        for operation in ("add", "update", "summarize", "delete", "retrieve", "filter"):
            engine = create_engine(f"sqlite:///{(Path(temporary) / (operation + '.db')).as_posix()}")
            Base.metadata.create_all(engine)
            try:
                with Session(engine, expire_on_commit=False) as session:
                    if operation != "add":
                        add_memory(session, memory_id="python-version", content="Python 3.11",
                                   memory_type="project", source="synthetic fixture")
                    if operation == "summarize":
                        add_memory(session, memory_id="exception", content="Do not assume support for older versions.",
                                   memory_type="policy", source="synthetic fixture")
                    original = {row.memory_id: row.content for row in list_current_memories(session)}
                    saved = create_proposal(session, payload=_payload(operation), provider=SyntheticProvider())
                    decision = ProposalDecision(reviewer="demo-human", reason="Synthetic demo decision.")
                    applied = approve_proposal(session, saved.proposal_id, decision)
                    restored = rollback_proposal(session, saved.proposal_id, decision)
                    current = {row.memory_id: row.content for row in list_current_memories(session)}
                    results.append({
                        "operation": operation, "gate": saved.report["review"]["status"],
                        "no_change_control_varied": saved.report["no_change_controls"][0]["answer_changed"],
                        "stored_versions_written_on_approval": len(applied.applied_versions),
                        "status_after_rollback": restored.status,
                        "original_visible_content_restored": original == current,
                    })
            finally:
                engine.dispose()
    return {"provider": "synthetic_rules", "database_scope": "temporary",
            "production_memory_writes": False, "operations": results,
            "limitations": "Synthetic rules and caller-declared answer keys; this is a workflow smoke test, not live-model accuracy."}


def main() -> int:
    print(json.dumps(run_demo(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
