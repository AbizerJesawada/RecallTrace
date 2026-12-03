"""Round-trip tests for online backup, verification, and restore."""

import sqlite3
from pathlib import Path

import pytest

from recalltrace.ops.backup import (
    BackupError,
    backup_database,
    restore_database,
    verify_backup,
)


def make_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "CREATE TABLE recalltrace_schema ("
            "revision INTEGER PRIMARY KEY, "
            "applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute("INSERT INTO recalltrace_schema (revision) VALUES (1)")
        connection.execute("CREATE TABLE notes (id TEXT PRIMARY KEY, body TEXT)")
        connection.execute("INSERT INTO notes VALUES ('a', 'original')")
        connection.commit()
    finally:
        connection.close()


def read_body(path: Path) -> str:
    connection = sqlite3.connect(path)
    try:
        return connection.execute("SELECT body FROM notes WHERE id = 'a'").fetchone()[0]
    finally:
        connection.close()


def test_backup_manifest_records_digest_integrity_and_schema(tmp_path):
    source = tmp_path / "source.db"
    make_database(source)

    manifest = backup_database(source, tmp_path / "backup.db")

    assert manifest.integrity == "ok"
    assert manifest.schema_revision == 1
    assert manifest.size_bytes > 0
    assert len(manifest.sha256) == 64
    assert Path(manifest.destination).exists()

    verified = verify_backup(manifest.destination, expected_sha256=manifest.sha256)
    assert verified.sha256 == manifest.sha256


def test_backup_refuses_to_overwrite_unless_asked(tmp_path):
    source = tmp_path / "source.db"
    make_database(source)
    destination = tmp_path / "backup.db"
    backup_database(source, destination)

    with pytest.raises(BackupError):
        backup_database(source, destination)

    backup_database(source, destination, overwrite=True)


def test_restore_round_trip_and_safety_copy(tmp_path):
    source = tmp_path / "source.db"
    make_database(source)
    backup = tmp_path / "backup.db"
    backup_database(source, backup)

    connection = sqlite3.connect(source)
    connection.execute("UPDATE notes SET body = 'changed' WHERE id = 'a'")
    connection.commit()
    connection.close()
    assert read_body(source) == "changed"

    result = restore_database(backup, source, force=True)

    assert read_body(source) == "original"
    assert result["integrity"] == "ok"
    assert result["safety_copy"] is not None
    assert Path(result["safety_copy"]).exists()


def test_restore_requires_force_for_existing_target(tmp_path):
    source = tmp_path / "source.db"
    make_database(source)
    backup = tmp_path / "backup.db"
    backup_database(source, backup)

    with pytest.raises(BackupError):
        restore_database(backup, source)


def test_restore_rejects_a_digest_mismatch(tmp_path):
    source = tmp_path / "source.db"
    make_database(source)
    backup = tmp_path / "backup.db"
    backup_database(source, backup)

    with pytest.raises(BackupError):
        restore_database(backup, tmp_path / "new.db", expected_sha256="0" * 64)


def test_corrupt_backup_is_rejected(tmp_path):
    corrupt = tmp_path / "corrupt.db"
    corrupt.write_bytes(b"this is not a sqlite database")

    with pytest.raises(BackupError):
        verify_backup(corrupt)


def test_missing_backup_is_rejected(tmp_path):
    with pytest.raises(BackupError):
        verify_backup(tmp_path / "missing.db")
