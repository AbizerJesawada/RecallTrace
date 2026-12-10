"""Explicit migration and online backup/restore into NEW files only."""

import argparse
from pathlib import Path
import sqlite3

from sqlalchemy import create_engine

from recalltrace.migrations import migrate_database


def copy_database(source: Path, destination: Path) -> None:
    source, destination = source.resolve(), destination.resolve()
    if not source.is_file() or source == destination:
        raise ValueError("Source must be an existing distinct database")
    with destination.open("xb"):
        pass
    # Online backup handles committed state, including WAL, unlike a file copy.
    with sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True) as original:
        with sqlite3.connect(destination) as copied:
            original.backup(copied)
            if copied.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Backup integrity check failed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["migrate", "backup", "restore"])
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Choose an existing database; this command does not silently seed one")
    if args.action in {"backup", "restore"}:
        if args.destination is None:
            parser.error("Backup/restore requires --destination (new file)")
        copy_database(args.database, args.destination)
    else:
        # Register tables without initializing the project's normal database.
        from recalltrace.context import tables  # noqa: F401 - registers tables with Base
        from recalltrace.memory import table, proposal_tables  # noqa: F401 - registers tables with Base
        engine = create_engine(f"sqlite:///{args.database.resolve().as_posix()}")
        try:
            migrate_database(engine)
        finally:
            engine.dispose()
    print(f"Completed {args.action}; existing source data was not erased.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
