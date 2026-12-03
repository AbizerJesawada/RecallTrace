"""Compatibility wrapper; installable as ``recalltrace-preflight``."""

from __future__ import annotations

import sys

from recalltrace.ops.cli import preflight_main


if __name__ == "__main__":
    sys.exit(preflight_main())
