"""Compatibility wrapper; installable as ``recalltrace-restore``."""

from __future__ import annotations

import sys

from recalltrace.ops.cli import restore_main


if __name__ == "__main__":
    sys.exit(restore_main())
