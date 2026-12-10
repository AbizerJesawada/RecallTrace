"""Revision-1 upgrades must preserve the memory/proposal audit trail."""

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from recalltrace.database import Base, configure_sqlite
from recalltrace.memory.proposal_tables import MemoryProposalRow, MemoryProposalAuditRow
from recalltrace.memory.store import add_memory, get_memory_history
from recalltrace.memory.table import MemoryVersionRow
from recalltrace.migrations import CURRENT_REVISION, migrate_database


def test_revision_one_upgrade_preserves_existing_rows_and_is_idempotent(tmp_path):
    engine = configure_sqlite(create_engine(f"sqlite:///{(tmp_path / 'upgrade.db').as_posix()}"))
    try:
        Base.metadata.create_all(engine, tables=[
            MemoryVersionRow.__table__, MemoryProposalRow.__table__, MemoryProposalAuditRow.__table__,
        ])
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE recalltrace_schema (revision INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("INSERT INTO recalltrace_schema VALUES (1)")
        with Session(engine) as session:
            add_memory(session, memory_id="original", content="Keep this fact", memory_type="fact", source="fixture")
            session.add(MemoryProposalRow(
                proposal_id="legacy", status="pending", operation="update", author="reviewer",
                snapshot_json='{"legacy":true}', report_json='{"legacy":true}',
                snapshot_hash="original-snapshot-hash", report_hash="original-report-hash",
            ))
            session.commit()
        assert "regression_tests" not in inspect(engine).get_table_names()
        migrate_database(engine)
        migrate_database(engine)
        assert {"regression_tests", "regression_memories"} <= set(inspect(engine).get_table_names())
        with Session(engine) as session:
            assert get_memory_history(session, "original")[0].content == "Keep this fact"
            original = session.get(MemoryProposalRow, "legacy")
            assert original.snapshot_json == '{"legacy":true}'
            assert original.report_hash == "original-report-hash"
            assert session.connection().exec_driver_sql("SELECT revision FROM recalltrace_schema ORDER BY revision").scalars().all() == [1, 2, 3]
            assert session.connection().exec_driver_sql("PRAGMA foreign_key_check").all() == []
    finally:
        engine.dispose()


def test_new_database_gets_revision_three_tables(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'new.db').as_posix()}")
    try:
        migrate_database(engine)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT MAX(revision) FROM recalltrace_schema").scalar_one() == CURRENT_REVISION
        assert {"regression_tests", "regression_lifecycle"} <= set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_revision_two_upgrade_preserves_regression_root_bytes(tmp_path):
    from recalltrace.decision.stored_memory import canonical_json, digest
    from recalltrace.memory.proposal_tables import RegressionTestRow, RegressionMemoryRow

    engine = configure_sqlite(create_engine(f"sqlite:///{(tmp_path / 'upgrade2.db').as_posix()}"))
    document = canonical_json({'legacy': 'frozen regression root'})
    try:
        Base.metadata.create_all(engine, tables=[
            MemoryVersionRow.__table__, MemoryProposalRow.__table__, MemoryProposalAuditRow.__table__,
            RegressionTestRow.__table__, RegressionMemoryRow.__table__,
        ])
        with engine.begin() as connection:
            connection.exec_driver_sql('CREATE TABLE recalltrace_schema (revision INTEGER PRIMARY KEY)')
            connection.exec_driver_sql('INSERT INTO recalltrace_schema VALUES (1), (2)')
        with Session(engine) as session:
            session.add(MemoryProposalRow(
                proposal_id='legacy-source', status='pending', operation='update', author='human',
                snapshot_json='{}', report_json='{}', snapshot_hash=digest('{}'), report_hash=digest('{}'),
            ))
            session.flush()
            session.add(RegressionTestRow(regression_id='legacy-regression', source_proposal_id='legacy-source',
                source_task_id='task', document_json=document, case_hash=digest(document)))
            session.flush()
            session.add(RegressionMemoryRow(regression_id='legacy-regression', memory_id='m'))
            session.commit()
        assert 'regression_lifecycle' not in inspect(engine).get_table_names()
        migrate_database(engine)
        migrate_database(engine)
        assert 'regression_lifecycle' in inspect(engine).get_table_names()
        with Session(engine) as session:
            root = session.get(RegressionTestRow, 'legacy-regression')
            assert root.document_json == document and root.case_hash == digest(document)
            assert session.get(RegressionMemoryRow, ('legacy-regression', 'm')) is not None
            assert session.connection().exec_driver_sql('SELECT COUNT(*) FROM regression_lifecycle').scalar_one() == 0
            assert session.connection().exec_driver_sql('SELECT revision FROM recalltrace_schema ORDER BY revision').scalars().all() == [1, 2, 3]
            assert session.connection().exec_driver_sql('PRAGMA foreign_key_check').all() == []
    finally:
        engine.dispose()


def test_future_schema_is_not_downgraded(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'future.db').as_posix()}")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE recalltrace_schema (revision INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("INSERT INTO recalltrace_schema VALUES (999)")
        with pytest.raises(ValueError, match="newer"):
            migrate_database(engine)
        assert "regression_tests" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()
