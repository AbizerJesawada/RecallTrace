"""Create a NEW, explicitly selected synthetic UI database; never overwrite one."""

import argparse
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.database import Base
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.memory.proposal_schemas import ProposalCreate
from recalltrace.memory.proposals import create_proposal
from recalltrace.memory.store import add_memory


class DemoProvider:
    def evaluate(self, request):
        note = next(item for item in request.evidence if item.kind == "memory")
        return TaskResult(request.task_id, TaskStatus.ANSWERED,
                          "Yes" if "3.11" in note.content else "No",
                          "Synthetic rule: NovaLib requires Python 3.11 or later.",
                          (note.evidence_id,), (), "synthetic_rules")

    def describe_configuration(self):
        return {"provider": "synthetic_rules", "live_inference": False}


def seed(path: Path) -> list[str]:
    path = path.resolve()
    if not path.parent.is_dir():
        raise ValueError("Choose a new database inside an existing directory.")
    # Exclusive creation refuses existing files, including the user's normal DB.
    with path.open("xb"):
        pass
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    ids = []
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            for label, proposed, known in (
                ("clean", "Project uses Python 3.11 (confirmed).", True),
                ("harmful", "Project uses Python 3.9.", True),
                ("unknown", "Project uses Python 3.11 (confirmed).", False),
            ):
                memory_id = f"demo-{label}-python"
                add_memory(session, memory_id=memory_id, content="Project uses Python 3.11.",
                           memory_type="project", source="synthetic UI fixture")
                key = {"status": "answered", "answer": "Yes", "author": "demo-author",
                       "source": "synthetic rule key; not independent ground truth"}
                payload = ProposalCreate.model_validate({
                    "author": "synthetic-demo", "change": {
                        "operation": "update", "memory_id": memory_id, "expected_version": 1,
                        "content": proposed, "source": "synthetic proposal",
                    }, "cases": [{
                        "task_id": f"demo-{label}", "question": "Can this project use NovaLib?",
                        "memories": [{"memory_id": memory_id, "version": 1}],
                        "expected_baseline": key, "expected_candidate": key if known else None,
                    }],
                })
                ids.append(create_proposal(session, payload=payload, provider=DemoProvider()).proposal_id)
    finally:
        engine.dispose()
    return ids


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    args = parser.parse_args()
    try:
        ids = seed(args.database)
    except (OSError, ValueError) as error:
        print(f"Demo database was not created: {error}")
        return 1
    print(f"Created synthetic demo database: {args.database.resolve()}")
    print(f"Saved {len(ids)} pending proposals; no approval performed; no live model called.")
    print("Set RECALLTRACE_DATABASE_PATH to this database before starting the API.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
