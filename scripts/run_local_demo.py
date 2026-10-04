"""Seed a NEW synthetic database and optionally serve it on localhost."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

from scripts.seed_review_ui import seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path,
                        help="New .db filename inside an existing directory; never overwrites")
    parser.add_argument("--serve", action="store_true", help="Run the API on localhost after seeding")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose an unprivileged port between 1024 and 65535")
    path = args.database.resolve()
    if path.suffix != ".db" or not path.parent.is_dir():
        parser.error("Choose a new .db file in an existing directory")
    try:
        ids = seed(path)
    except (OSError, ValueError) as error:
        parser.error(f"No database was overwritten: {error}")
    print(f"Created synthetic database: {path}", flush=True)
    print(f"Pending proposal IDs: {', '.join(ids)}", flush=True)
    if not args.serve:
        print("Start the API separately with RECALLTRACE_DATABASE_PATH set to this file.")
        return 0
    env = os.environ.copy()
    env["RECALLTRACE_DATABASE_PATH"] = str(path)
    env["RECALLTRACE_ENABLE_ADMIN_WRITES"] = "false"
    print(f"Serving synthetic API at http://127.0.0.1:{args.port} (Ctrl+C to stop)", flush=True)
    return subprocess.call([sys.executable, "-m", "uvicorn", "recalltrace.main:app",
                            "--host", "127.0.0.1", "--port", str(args.port)], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
