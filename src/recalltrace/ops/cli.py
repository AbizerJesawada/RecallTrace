"""Console entry points for the operational tools.

Installed as ``recalltrace-preflight``, ``recalltrace-backup``, and
``recalltrace-restore`` so they work inside the container image, where the
repository ``scripts/`` directory is intentionally absent.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from recalltrace.database import DATABASE_PATH
from recalltrace.ops.backup import BackupError, backup_database, restore_database
from recalltrace.ops.config import preflight_report


def preflight_main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="recalltrace-preflight",
        description="Check deployment configuration before starting RecallTrace.",
    )
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="return a non-zero status when warnings are present",
    )
    args = parser.parse_args(argv)

    report = preflight_report()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        summary = report["summary"]
        print(f"environment : {summary['environment']}")
        print(f"version     : {summary['version']} ({summary['build_sha']})")
        print(f"auth mode   : {summary['auth_mode']}")
        print(f"database    : {summary['database_path']}")
        print(f"ready       : {report['ready']}")
        for issue in report["issues"]:
            print(f"  [{issue['severity']}] {issue['code']}: {issue['message']}")
        if not report["issues"]:
            print("  no findings")

    if not report["ready"]:
        return 1
    if args.strict and report["warning_count"]:
        return 1
    return 0


def backup_main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="recalltrace-backup",
        description="Create a consistent online backup of the RecallTrace database.",
    )
    parser.add_argument(
        "--source",
        default=str(DATABASE_PATH),
        help="SQLite database to snapshot (default: configured database)",
    )
    parser.add_argument("--destination", required=True, help="backup file to write")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing file")
    parser.add_argument(
        "--manifest",
        help="manifest path (default: <destination>.manifest.json)",
    )
    parser.add_argument("--json", action="store_true", help="print the manifest only")
    args = parser.parse_args(argv)

    try:
        manifest = backup_database(
            args.source,
            args.destination,
            overwrite=args.overwrite,
        )
    except BackupError as error:
        print(f"backup failed: {error}", file=sys.stderr)
        return 1

    manifest_path = Path(
        args.manifest or f"{args.destination}.manifest.json"
    ).expanduser()
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest.as_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    if args.json:
        print(json.dumps(manifest.as_dict(), indent=2, sort_keys=True))
    else:
        print(f"backup written : {manifest.destination}")
        print(f"size           : {manifest.size_bytes} bytes")
        print(f"sha256         : {manifest.sha256}")
        print(f"schema         : {manifest.schema_revision}")
        print(f"integrity      : {manifest.integrity}")
        print(f"manifest       : {manifest_path}")
    return 0


def restore_main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="recalltrace-restore",
        description="Restore the RecallTrace database from a verified backup.",
    )
    parser.add_argument("--backup", required=True, help="verified backup file")
    parser.add_argument(
        "--target",
        default=str(DATABASE_PATH),
        help="database to restore (default: configured database)",
    )
    parser.add_argument("--force", action="store_true", help="replace an existing target")
    parser.add_argument(
        "--sha256",
        help="require the backup to match this digest before restoring",
    )
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    try:
        result = restore_database(
            args.backup,
            args.target,
            force=args.force,
            expected_sha256=args.sha256,
        )
    except BackupError as error:
        print(f"restore failed: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"restored  : {result['target']}")
        print(f"from      : {result['restored_from']}")
        print(f"backup sha: {result['backup_sha256']}")
        print(f"file sha  : {result['restored_sha256']}")
        print(f"schema    : {result['schema_revision']}")
        print(f"integrity : {result['integrity']}")
        print(f"safety    : {result['safety_copy'] or 'n/a'}")
        saved = Path(f"{result['restored_from']}.manifest.json")
        if saved.exists():
            print(f"manifest  : {saved}")
    return 0
