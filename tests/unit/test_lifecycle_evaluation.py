from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.database import Base
from recalltrace.decision.lifecycle_eval import evaluate_fixture, load_fixture
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.memory.store import add_memory


DATA = Path(__file__).resolve().parents[2] / "data/evaluation/lifecycle_dev.json"


def test_fixture_has_two_domains_unique_keys_and_prepared_labels():
    fixture, digest = load_fixture(DATA)
    assert len(fixture.domains) == 2
    assert len({case.id for domain in fixture.domains for case in domain.cases}) == 11
    assert len(digest) == 64
    assert "not model-generated" in fixture.label_source


def test_two_domain_fake_run_reports_path_separation_and_misses():
    report = evaluate_fixture(DATA, retrieval_limit=2)
    assert report["mode"] == "key_aware_fake_control"
    assert report["case_count"] == 11
    assert report["paths"]["no_memory"]["correct"] < report["paths"]["fixed_retrieval"]["correct"]
    assert report["paths"]["fixed_retrieval"] == report["paths"]["agent_selected"]
    assert report["usage"]["agent"]["model_calls"] >= 0
    assert report["usage"]["agent"]["elapsed_seconds"] >= 0
    assert report["usage"]["fixed_retrieval"]["elapsed_seconds"] >= 0
    # The fake availability oracle makes no model call, so tokens stay unknown.
    assert report["usage"]["agent"]["planner_tokens"] is None
    # Normalized lexical retrieval now covers the morphology and paraphrase
    # cases that the original overlap scorer missed. This is still lexical,
    # not semantic: see test_retrieval_normalization for the documented limits.
    assert report["retrieval"]["recall"] == 1.0
    assert report["retrieval"]["precision"] >= 0.6
    cases = {case["case_id"]: case for case in report["cases"]}
    assert cases["return-two-facts"]["context_omissions"] == []
    assert cases["return-paraphrase"]["context_omissions"] == []
    assert cases["return-conflict"]["retrieved_ids"] == []
    assert all(case["agent_selected"]["active_memory_writes"] == 0 for case in report["cases"])


def test_subject_identifier_is_a_filter_not_a_relevance_score():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            add_memory(session, memory_id="delivery", content="ORDER-003 delivered on September 5.",
                       memory_type="fact", source="fixture", metadata={"subject": "ORDER-003"})
            add_memory(session, memory_id="color", content="ORDER-003 packaging was blue.",
                       memory_type="fact", source="fixture", metadata={"subject": "ORDER-003"})
            result = retrieve_context(session, RetrievalRequest(
                query="ORDER-003 payment card number", subject="ORDER-003", as_of="2026-09-25"))
            assert result["evidence"] == []
    finally:
        engine.dispose()


def test_invalid_evaluation_labels_fail_closed(tmp_path):
    raw = DATA.read_text(encoding="utf-8")
    path = tmp_path / "bad.json"
    path.write_text(raw.replace('"split": "dev"', '"split": "unknown"', 1), encoding="utf-8")
    with pytest.raises(ValueError, match="recognized split"):
        load_fixture(path)


def test_holdout_requires_explicit_opt_in_without_model_call():
    path = DATA.with_name("lifecycle_holdout.json")
    fixture, digest = load_fixture(path)
    assert fixture.split == "holdout" and len(digest) == 64
    with pytest.raises(ValueError, match="explicit opt-in"):
        evaluate_fixture(path)
