import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from scripts.seed_review_ui import seed
from recalltrace.memory.proposals import list_proposals


def test_demo_is_isolated_has_three_gates_and_refuses_existing_database(tmp_path):
    path = tmp_path / "demo.db"
    ids = seed(path)
    assert len(ids) == 3
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    try:
        with Session(engine) as session:
            proposals = list_proposals(session)
            assert {value.report["review"]["status"] for value in proposals} == {
                "ready_for_review", "harmful", "inconclusive",
            }
            assert all(value.status == "pending" for value in proposals)
            assert all(value.snapshot["provider_configuration"]["live_inference"] is False for value in proposals)
        original = path.read_bytes()
        with pytest.raises(FileExistsError):
            seed(path)
        assert path.read_bytes() == original
    finally:
        engine.dispose()


def test_seed_refuses_missing_parent(tmp_path):
    with pytest.raises(ValueError):
        seed(tmp_path / "missing" / "demo.db")
