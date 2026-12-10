"""Small ordered SQLite migrations; explicit transaction, no destructive downgrade."""

from sqlalchemy import Engine, inspect

from recalltrace.database import Base


CURRENT_REVISION = 3


def migrate_database(engine: Engine) -> None:
    # Register additive regression tables even for direct migration callers.
    from recalltrace.memory.proposal_tables import RegressionMemoryRow, RegressionTestRow, RegressionLifecycleRow
    _ = (RegressionMemoryRow, RegressionTestRow, RegressionLifecycleRow)
    if engine.dialect.name != "sqlite":
        raise ValueError("RecallTrace migrations require SQLite")
    with engine.connect() as connection:
        # sqlite3 legacy mode otherwise need not wrap DDL in a transaction.
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            connection.exec_driver_sql(
                "CREATE TABLE IF NOT EXISTS recalltrace_schema "
                "(revision INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            revision = connection.exec_driver_sql(
                "SELECT COALESCE(MAX(revision), 0) FROM recalltrace_schema"
            ).scalar_one()
            if revision > CURRENT_REVISION:
                raise ValueError("Database schema is newer than this application")
            if revision < 1:
                inspector = inspect(connection)
                if "memory_versions" in inspector.get_table_names():
                    columns = {item["name"] for item in inspector.get_columns("memory_versions")}
                    if "metadata_json" not in columns:
                        connection.exec_driver_sql(
                            "ALTER TABLE memory_versions ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'"
                        )
                Base.metadata.create_all(connection)
                connection.exec_driver_sql("INSERT INTO recalltrace_schema(revision) VALUES (1)")
            else:
                Base.metadata.create_all(connection)
            if revision < 2:
                # Additive append-only regression library and dependency index.
                connection.exec_driver_sql("INSERT INTO recalltrace_schema(revision) VALUES (2)")
            if revision < 3:
                # Lifecycle history is additive; immutable revision-1 captures remain byte-for-byte unchanged.
                connection.exec_driver_sql("INSERT INTO recalltrace_schema(revision) VALUES (3)")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
