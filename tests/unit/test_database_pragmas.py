"""The SQLite connection settings that reliability depends on."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.context.message_store import add_message
from recalltrace.context.session_store import create_conversation
from recalltrace.database import configure_sqlite
from recalltrace.memory.store import add_memory, delete_memory, update_memory
from recalltrace.migrations import migrate_database


def test_sqlite_pragmas_are_applied_to_each_connection(tmp_path):
    engine = configure_sqlite(create_engine(f"sqlite:///{(tmp_path / 'state.db').as_posix()}"))
    try:
        for _ in range(2):  # the listener runs on every new connection
            with engine.connect() as connection:
                assert connection.exec_driver_sql("PRAGMA journal_mode").scalar_one().lower() == "wal"
                assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 5000
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                assert connection.exec_driver_sql("PRAGMA synchronous").scalar_one() == 1
    finally:
        engine.dispose()


def test_foreign_key_writes_survive_wal_configuration(tmp_path):
    """Enforcing foreign keys must not break the app's own write paths."""

    engine = configure_sqlite(create_engine(f"sqlite:///{(tmp_path / 'writes.db').as_posix()}"))
    migrate_database(engine)
    try:
        with Session(engine, expire_on_commit=False) as session:
            add_memory(
                session,
                memory_id="m1",
                content="ORDER-003 ships on 2026-09-05.",
                memory_type="fact",
                source="fixture",
                metadata={"subject": "ORDER-003"},
            )
            # A new version points parent_id at the first row (self foreign key).
            update_memory(session, memory_id="m1", content="ORDER-003 ships on 2026-09-06.",
                          source="fixture")
            delete_memory(session, memory_id="m1", source="fixture")
            session.commit()

            create_conversation(session, session_id="conv-1")
            add_message(session, session_id="conv-1", role="user", content="hello")
            session.commit()

            assert session.connection().exec_driver_sql("PRAGMA foreign_key_check").all() == []
    finally:
        engine.dispose()
