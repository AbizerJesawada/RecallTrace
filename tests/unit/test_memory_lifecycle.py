from datetime import date

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from recalltrace.context import tables  # noqa: F401 - registers tables with Base
from recalltrace.memory import proposal_tables  # noqa: F401 - registers tables with Base
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalDecision
from recalltrace.memory.proposals import create_proposal, approve_proposal, rollback_proposal
from recalltrace.memory.metadata import MemoryMetadata, read_metadata
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context, labelled_retrieval_scores
from recalltrace.memory.store import add_memory, update_memory, delete_memory, get_memory_history
from recalltrace.migrations import migrate_database
from scripts.database_lifecycle import copy_database


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    migrate_database(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    engine.dispose()


def note(session, name="delivery", content="ORDER-003 delivery date 2026-09-05", **metadata):
    return add_memory(session, memory_id=name, content=content, memory_type="fact", source="fixture",
                      metadata={"subject": "ORDER-003", **metadata})


def query(session, **options):
    return retrieve_context(session, RetrievalRequest(query="delivery date", subject="ORDER-003",
                                                      as_of=date(2026, 9, 25), **options))


def test_relevance_and_wrong_subject(session):
    note(session)
    note(session, "other", subject="ORDER-002")
    note(session, "noise", "ORDER-003 favorite colour blue")
    result = query(session)
    assert [x["evidence_id"] for x in result["evidence"]] == ["delivery"]
    assert {x["reason"] for x in result["trace"]} == {"included", "wrong_subject", "no_lexical_match"}
    assert result["source_authenticity_verified"] is False
    assert labelled_retrieval_scores([(result, {"delivery"})])["recall"] == 1.0
    assert labelled_retrieval_scores([(result, {"delivery"})])["precision"] == 1.0


@pytest.mark.parametrize("day,included", [("2026-09-04", False), ("2026-09-05", True),
                                          ("2026-09-30", True), ("2026-10-01", False)])
def test_validity_boundaries(session, day, included):
    note(session, valid_from="2026-09-05", valid_to="2026-09-30")
    result = retrieve_context(session, RetrievalRequest(query="delivery", subject="ORDER-003", as_of=day))
    assert bool(result["evidence"]) is included


def test_missing_source_unknown_subject_shared_opt_in(session):
    note(session, source_available=False)
    add_memory(session, memory_id="legacy", content="delivery date", memory_type="fact", source="fixture")
    note(session, "shared", "delivery date rule", subject="*")
    result = query(session)
    assert not result["evidence"]
    assert {x["reason"] for x in result["trace"]} == {"missing_source", "unknown_subject", "wrong_subject"}
    assert [x["evidence_id"] for x in query(session, include_shared=True)["evidence"]] == ["shared"]


def test_conflicts_abstain_duplicates_deduplicate_and_budget(session):
    note(session, fact_key="delivery")
    note(session, "contradiction", "ORDER-003 delivery date 2026-09-06", fact_key="delivery")
    assert not query(session)["evidence"]
    assert all(x["reason"] == "conflicting_fact" for x in query(session)["trace"])
    delete_memory(session, memory_id="contradiction", source="fixture")
    note(session, "duplicate", fact_key="delivery")
    result = query(session)
    assert result["hits"] == 1
    assert "duplicate" in {x["reason"] for x in result["trace"]}
    assert not query(session, context_characters=1)["evidence"]


def test_scan_budget_and_invalid_interval(session):
    note(session)
    note(session, "second")
    with pytest.raises(ValueError, match="scan budget"):
        query(session, scan_limit=1)
    with pytest.raises(ValueError, match="valid_from"):
        MemoryMetadata(valid_from="2026-10-01", valid_to="2026-09-01")


def test_updates_forgetting_current_only_and_metadata(session):
    note(session, fact_key="delivery", valid_to="2026-12-01")
    update_memory(session, memory_id="delivery", content="ORDER-003 delivery date 2026-09-06", source="correction")
    result = query(session)
    assert result["evidence"][0]["version"] == 2
    assert "09-06" in result["evidence"][0]["content"]
    delete_memory(session, memory_id="delivery", source="forget")
    assert not query(session)["evidence"]
    assert read_metadata(get_memory_history(session, "delivery")[-1]).subject == "ORDER-003"
    assert read_metadata(get_memory_history(session, "delivery")[-1]).fact_key == "delivery"


def test_legacy_migration_idempotent_restart_backup_restore(tmp_path):
    source = tmp_path / "old.db"
    engine = create_engine(f"sqlite:///{source.as_posix()}")
    # Real previous table shape, not create_all against the new model.
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE memory_versions (id INTEGER PRIMARY KEY, memory_id TEXT, "
                                "branch TEXT, version INTEGER, content TEXT, memory_type TEXT, source TEXT, "
                                "operation TEXT, is_deleted BOOLEAN, parent_id INTEGER, created_at DATETIME)"))
        connection.execute(text("INSERT INTO memory_versions VALUES "
                                "(1,'legacy','active',1,'delivery date','fact','fixture','add',0,NULL,'2026-09-05')"))
    migrate_database(engine)
    migrate_database(engine)
    with Session(engine) as session:
        row = get_memory_history(session, "legacy")[0]
        assert read_metadata(row).subject is None
        assert read_metadata(row).origin == "unknown"
        assert row.content == "delivery date"
    engine.dispose()
    backup, restored = tmp_path / "backup.db", tmp_path / "restored.db"
    copy_database(source, backup)
    copy_database(backup, restored)
    with pytest.raises(FileExistsError):
        copy_database(source, backup)
    restarted = create_engine(f"sqlite:///{restored.as_posix()}")
    migrate_database(restarted)
    with Session(restarted) as session:
        assert get_memory_history(session, "legacy")[0].content == "delivery date"
    restarted.dispose()


def test_future_schema_refused_without_changes(session):
    session.execute(text("INSERT INTO recalltrace_schema(revision) VALUES (999)"))
    session.commit()
    with pytest.raises(ValueError, match="newer"):
        migrate_database(session.get_bind())


def test_review_audit_survives_restart_and_rollback(tmp_path):
    class Provider:
        def evaluate(self, request):
            from recalltrace.decision.task_models import TaskResult, TaskStatus
            memory = next(item for item in request.evidence if item.kind == "memory")
            return TaskResult(request.task_id, TaskStatus.ANSWERED, "Yes", "Synthetic confirmed fact",
                              (memory.evidence_id,), (), "synthetic")

    path = tmp_path / "review.db"
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    migrate_database(engine)
    with Session(engine) as session:
        add_memory(session, memory_id="python", content="Project uses Python 3.11", memory_type="fact",
                   source="fixture", metadata={"subject": "project-A", "fact_key": "python"})
        payload = ProposalCreate.model_validate({
            "author": "fixture", "change": {"operation": "update", "memory_id": "python",
                "expected_version": 1, "content": "Project uses Python 3.11 (confirmed)", "source": "review"},
            "cases": [{"task_id": "setup", "question": "Can it run?",
                "memories": [{"memory_id": "python", "version": 1, "subject": "project-A"}],
                "expected_baseline": {"status": "answered", "answer": "Yes", "author": "fixture", "source": "fixture"},
                "expected_candidate": {"status": "answered", "answer": "Yes", "author": "fixture", "source": "fixture"}}],
        })
        proposal_id = create_proposal(session, payload=payload, provider=Provider()).proposal_id
    engine.dispose()
    reopened = create_engine(f"sqlite:///{path.as_posix()}")
    migrate_database(reopened)
    with Session(reopened) as session:
        decision = ProposalDecision(reviewer="human", reason="Fixture checked")
        applied = approve_proposal(session, proposal_id, decision)
        assert applied.audit[-1].action == "applied"
        assert read_metadata(get_memory_history(session, "python")[-1]).subject == "project-A"
        restored = rollback_proposal(session, proposal_id, decision)
        assert restored.audit[-1].action == "rolled_back"
        assert len(get_memory_history(session, "python")) == 3
    reopened.dispose()
