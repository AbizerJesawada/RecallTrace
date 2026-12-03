"""Compatibility wrapper; installable as ``recalltrace-backup``."""

from __future__ import annotations

import sys

from recalltrace.ops.cli import backup_main


if __name__ == "__main__":
    sys.exit(backup_main())
