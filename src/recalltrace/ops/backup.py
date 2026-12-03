"""Online SQLite backup, verification, and restore helpers.

The API keeps SQLite in WAL mode. Copying the database file with a normal file
copy can capture a torn write while the service is running. These helpers use
SQLite's own online backup API, which produces a consistent snapshot, then run
``PRAGMA integrity_check`` and record a SHA-256 digest.

Restores overwrite the target, so they are intended for a stopped service. A
``-pre-restore`` safety copy is written before a forced restore.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3


class BackupError(RuntimeError):
    """Raised when a backup cannot be created, verified, or restored."""


@dataclass(frozen=True, slots=True)
class BackupManifest:
    """Metadata recorded next to a backup file."""

    source: str
    destination: str
    created_at: str
    size_bytes: int
    sha256: str
    schema_revision: int
    integrity: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def _uri(path: Path) -> str:
    return f"{path.resolve().as_uri()}?mode=ro"


def _connect_read_only(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(_uri(path), uri=True, timeout=10.0)


def _integrity(connection: sqlite3.Connection) -> str:
    row = connection.execute("PRAGMA integrity_check").fetchone()
    return str(row[0]) if row else "unknown"


def _revision(connection: sqlite3.Connection) -> int:
    try:
        row = connection.execute(
            "SELECT COALESCE(MAX(revision), 0) FROM recalltrace_schema"
        ).fetchone()
    except sqlite3.Error:
        return 0
    return int(row[0]) if row else 0


def _digest(path: Path) -> str:
    hasher = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_backup(
    backup_path: str | Path,
    *,
    expected_sha256: str | None = None,
) -> BackupManifest:
    """Check that a file is a readable, internally consistent SQLite database."""

    path = Path(backup_path).expanduser().resolve()
    if not path.exists():
        raise BackupError(f"Backup file does not exist: {path}")
    if not path.is_file():
        raise BackupError(f"Backup path is not a file: {path}")

    digest = _digest(path)
    if expected_sha256 and digest.lower() != expected_sha256.lower():
        raise BackupError("Backup digest does not match the expected value.")

    try:
        connection = _connect_read_only(path)
    except sqlite3.Error as error:
        raise BackupError(f"Backup cannot be opened: {error}") from error
    try:
        integrity = _integrity(connection)
        revision = _revision(connection)
    except sqlite3.Error as error:
        raise BackupError(f"Backup integrity check failed: {error}") from error
    finally:
        connection.close()

    if integrity != "ok":
        raise BackupError(f"Backup integrity check failed: {integrity}")

    stat = path.stat()
    return BackupManifest(
        source=str(path),
        destination=str(path),
        created_at=datetime.fromtimestamp(
            stat.st_mtime, tz=timezone.utc
        ).isoformat(),
        size_bytes=stat.st_size,
        sha256=digest,
        schema_revision=revision,
        integrity=integrity,
    )


def backup_database(
    source_path: str | Path,
    destination_path: str | Path,
    *,
    overwrite: bool = False,
) -> BackupManifest:
    """Create a consistent snapshot of ``source_path`` at ``destination_path``."""

    source = Path(source_path).expanduser().resolve()
    destination = Path(destination_path).expanduser().resolve()
    if not source.exists():
        raise BackupError(f"Source database does not exist: {source}")
    if destination.exists() and not overwrite:
        raise BackupError(
            f"Destination already exists: {destination}. Pass overwrite=True to replace it."
        )
    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary = destination.with_name(destination.name + ".partial")
    if temporary.exists():
        temporary.unlink()

    try:
        source_connection = _connect_read_only(source)
        destination_connection = sqlite3.connect(temporary, timeout=10.0)
        try:
            source_connection.backup(destination_connection)
            destination_connection.execute("PRAGMA journal_mode=DELETE")
            destination_connection.commit()
        finally:
            destination_connection.close()
            source_connection.close()
        if destination.exists():
            destination.unlink()
        temporary.replace(destination)
    except sqlite3.Error as error:
        if temporary.exists():
            temporary.unlink()
        raise BackupError(f"Backup failed: {error}") from error

    manifest = verify_backup(destination)
    return BackupManifest(
        source=str(source),
        destination=str(destination),
        created_at=datetime.now(timezone.utc).isoformat(),
        size_bytes=manifest.size_bytes,
        sha256=manifest.sha256,
        schema_revision=manifest.schema_revision,
        integrity=manifest.integrity,
    )


def restore_database(
    backup_path: str | Path,
    target_path: str | Path,
    *,
    force: bool = False,
    expected_sha256: str | None = None,
) -> dict[str, object]:
    """Restore ``backup_path`` into ``target_path``.

    The target is overwritten. Stop the API first. When ``force`` is true and the
    target exists, a ``<target>.pre-restore-<timestamp>`` copy is written first.
    """

    backup = Path(backup_path).expanduser().resolve()
    target = Path(target_path).expanduser().resolve()
    manifest = verify_backup(backup, expected_sha256=expected_sha256)

    safety_copy: str | None = None
    if target.exists():
        if not force:
            raise BackupError(
                f"Target already exists: {target}. Pass force=True to replace it."
            )
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safety = target.with_name(f"{target.name}.pre-restore-{stamp}")
        backup_database(target, safety)
        safety_copy = str(safety)

    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        backup_connection = _connect_read_only(backup)
        target_connection = sqlite3.connect(target, timeout=10.0)
        try:
            backup_connection.backup(target_connection)
            target_connection.execute("PRAGMA journal_mode=WAL")
            target_connection.commit()
        finally:
            target_connection.close()
            backup_connection.close()
    except sqlite3.Error as error:
        raise BackupError(f"Restore failed: {error}") from error

    # A stale WAL from the replaced database must not be replayed.
    for suffix in ("-wal", "-shm"):
        sidecar = target.with_name(target.name + suffix)
        if sidecar.exists():
            sidecar.unlink()

    restored = verify_backup(target)
    return {
        "restored_from": str(backup),
        "target": str(target),
        "safety_copy": safety_copy,
        "backup_sha256": manifest.sha256,
        "restored_sha256": restored.sha256,
        "schema_revision": restored.schema_revision,
        "integrity": restored.integrity,
        "backup_manifest": manifest.as_dict(),
    }


__all__ = [
    "BackupError",
    "BackupManifest",
    "backup_database",
    "restore_database",
    "verify_backup",
]
