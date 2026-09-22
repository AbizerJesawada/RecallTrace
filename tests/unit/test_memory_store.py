from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from recalltrace.database import Base
from recalltrace.memory.store import (
    add_memory,
    delete_memory,
    get_current_memory,
    get_memory_history,
    update_memory,
)


@pytest.fixture
def database_session() -> Generator[Session, None, None]:
    test_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)

    testing_session = sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
    )

    with testing_session() as session:
        yield session

    test_engine.dispose()


def test_add_and_retrieve_memory(database_session: Session) -> None:
    created = add_memory(
        database_session,
        memory_id="return-policy",
        content="Returns are allowed within 30 days.",
        memory_type="policy",
        source="DemoMart policy V2",
        branch="active",
    )

    retrieved = get_current_memory(
        database_session,
        memory_id="return-policy",
        branch="active",
    )

    assert retrieved is not None
    assert retrieved.id == created.id
    assert retrieved.memory_id == "return-policy"
    assert retrieved.version == 1
    assert retrieved.operation == "add"
    assert retrieved.is_deleted is False


def test_active_and_candidate_branches_are_isolated(
    database_session: Session,
) -> None:
    add_memory(
        database_session,
        memory_id="return-policy",
        content="Trusted active policy",
        memory_type="policy",
        source="Approved policy",
        branch="active",
    )

    add_memory(
        database_session,
        memory_id="return-policy",
        content="Proposed candidate policy",
        memory_type="policy",
        source="Memory repair proposal",
        branch="candidate",
    )

    active = get_current_memory(
        database_session,
        "return-policy",
        "active",
    )
    candidate = get_current_memory(
        database_session,
        "return-policy",
        "candidate",
    )

    assert active is not None
    assert candidate is not None
    assert active.content == "Trusted active policy"
    assert candidate.content == "Proposed candidate policy"
    assert active.id != candidate.id


def test_update_creates_new_version_and_preserves_history(
    database_session: Session,
) -> None:
    first = add_memory(
        database_session,
        memory_id="return-policy",
        content="Returns are allowed within 45 days.",
        memory_type="policy",
        source="DemoMart policy V1",
        branch="active",
    )

    second = update_memory(
        database_session,
        memory_id="return-policy",
        content="Returns are allowed within 30 days.",
        source="DemoMart policy V2",
        branch="active",
    )

    history = get_memory_history(
        database_session,
        "return-policy",
        "active",
    )

    assert len(history) == 2
    assert first.version == 1
    assert second.version == 2
    assert second.parent_id == first.id
    assert history[0].content == "Returns are allowed within 45 days."
    assert history[1].content == "Returns are allowed within 30 days."


def test_delete_creates_tombstone_and_preserves_history(
    database_session: Session,
) -> None:
    original = add_memory(
        database_session,
        memory_id="temporary-policy",
        content="Temporary policy information",
        memory_type="policy",
        source="DemoMart",
        branch="active",
    )

    tombstone = delete_memory(
        database_session,
        memory_id="temporary-policy",
        source="Policy removed by administrator",
        branch="active",
    )

    current = get_current_memory(
        database_session,
        "temporary-policy",
        "active",
    )
    history = get_memory_history(
        database_session,
        "temporary-policy",
        "active",
    )

    assert current is None
    assert len(history) == 2
    assert tombstone.version == 2
    assert tombstone.operation == "delete"
    assert tombstone.is_deleted is True
    assert tombstone.parent_id == original.id
    assert history[0].is_deleted is False


def test_updating_candidate_does_not_change_active_memory(
    database_session: Session,
) -> None:
    add_memory(
        database_session,
        memory_id="personalized-item-policy",
        content="Trusted active policy",
        memory_type="policy",
        source="Approved policy",
        branch="active",
    )

    add_memory(
        database_session,
        memory_id="personalized-item-policy",
        content="First candidate proposal",
        memory_type="policy",
        source="Repair proposal",
        branch="candidate",
    )

    update_memory(
        database_session,
        memory_id="personalized-item-policy",
        content="Improved candidate proposal",
        source="Revised repair proposal",
        branch="candidate",
    )

    active = get_current_memory(
        database_session,
        "personalized-item-policy",
        "active",
    )
    candidate = get_current_memory(
        database_session,
        "personalized-item-policy",
        "candidate",
    )

    assert active is not None
    assert candidate is not None
    assert active.version == 1
    assert active.content == "Trusted active policy"
    assert candidate.version == 2
    assert candidate.content == "Improved candidate proposal"