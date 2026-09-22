from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from recalltrace.database import Base
from recalltrace.reliability.storage import (
    MemoryStorageUnavailableError,
    save_memory_row,
)
from recalltrace.memory.table import MemoryVersionRow


@pytest.fixture
def database_session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    testing_session = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    with testing_session() as session:
        yield session

    engine.dispose()


def create_row(
    memory_id: str,
    content: str,
) -> MemoryVersionRow:
    return MemoryVersionRow(
        memory_id=memory_id,
        branch="active",
        version=1,
        content=content,
        memory_type="policy",
        source="Reliability test",
        operation="add",
        is_deleted=False,
        parent_id=None,
    )


def count_rows(session: Session) -> int:
    statement = select(func.count()).select_from(
        MemoryVersionRow
    )
    return session.scalar(statement) or 0


def test_successful_write_is_committed(
    database_session: Session,
) -> None:
    row = create_row(
        "return-policy",
        "Returns are allowed within 30 days.",
    )

    saved = save_memory_row(database_session, row)

    assert saved is row
    assert saved.id is not None
    assert count_rows(database_session) == 1


def test_flush_failure_rolls_back_and_preserves_session(
    database_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = create_row(
        "return-policy",
        "Trusted active policy",
    )
    save_memory_row(database_session, original)

    failed_row = create_row(
        "failed-policy",
        "This row must not be saved.",
    )

    def fail_flush() -> None:
        raise OperationalError(
            "INSERT",
            {},
            Exception("simulated storage failure"),
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            database_session,
            "flush",
            fail_flush,
        )

        with pytest.raises(
            MemoryStorageUnavailableError,
            match="temporarily unavailable",
        ):
            save_memory_row(
                database_session,
                failed_row,
            )

    assert count_rows(database_session) == 1

    recovery_row = create_row(
        "recovery-policy",
        "The session works after rollback.",
    )
    save_memory_row(database_session, recovery_row)

    assert count_rows(database_session) == 2


def test_commit_failure_does_not_save_partial_memory(
    database_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failed_row = create_row(
        "failed-policy",
        "This transaction must be rolled back.",
    )

    def fail_commit() -> None:
        raise OperationalError(
            "COMMIT",
            {},
            Exception("simulated commit failure"),
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            database_session,
            "commit",
            fail_commit,
        )

        with pytest.raises(
            MemoryStorageUnavailableError,
        ):
            save_memory_row(
                database_session,
                failed_row,
            )

    assert count_rows(database_session) == 0

    recovery_row = create_row(
        "recovery-policy",
        "A later transaction can succeed.",
    )
    save_memory_row(database_session, recovery_row)

    assert count_rows(database_session) == 1