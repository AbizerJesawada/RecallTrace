"""Serve a disposable, synthetic review database for browser tests only."""

import os
from pathlib import Path
import tempfile


test_directory = tempfile.TemporaryDirectory(prefix="recalltrace-e2e-")
database = Path(test_directory.name) / "review.db"
os.environ["RECALLTRACE_DATABASE_PATH"] = str(database)
os.environ["RECALLTRACE_ENABLE_ADMIN_WRITES"] = "true"  # Needed for stale-write test on disposable DB.

from scripts.seed_review_ui import seed  # noqa: E402

ids = seed(database)
from recalltrace.api.decision import get_task_provider  # noqa: E402
from recalltrace.main import app  # noqa: E402
from scripts.seed_review_ui import DemoProvider  # noqa: E402

app.dependency_overrides[get_task_provider] = lambda: DemoProvider()

if __name__ == "__main__":
    import uvicorn

    print("Synthetic E2E proposal IDs:", ids, flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8001)
