"""Measure in-memory synthetic retrieval growth; no production DB or model."""

import argparse
import json
from time import perf_counter

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.database import Base
from recalltrace.memory.metadata import metadata_json
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.memory.table import MemoryVersionRow


def benchmark(sizes: list[int]) -> dict:
    rows = []
    for size in sizes:
        if not 1 <= size <= 10000:
            raise ValueError("Synthetic size must be between 1 and 10000")
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                entries = [MemoryVersionRow(
                    memory_id=f"distractor-{number}", branch="active", version=1,
                    content=f"OTHER-{number} has blue packaging.", memory_type="synthetic",
                    source="synthetic-benchmark", operation="add", is_deleted=False,
                    metadata_json=metadata_json({"subject": f"OTHER-{number}"}),
                ) for number in range(size - 1)]
                entries.append(MemoryVersionRow(
                    memory_id="target", branch="active", version=1,
                    content="Project ATLAS uses Python 3.11.", memory_type="synthetic",
                    source="synthetic-benchmark", operation="add", is_deleted=False,
                    metadata_json=metadata_json({"subject": "ATLAS", "fact_key": "python-version"}),
                ))
                session.add_all(entries)
                session.commit()
                started = perf_counter()
                result = retrieve_context(session, RetrievalRequest(
                    query="ATLAS Python version", subject="ATLAS", as_of="2026-10-01",
                    scan_limit=size, limit=2))
                rows.append({"notes": size, "elapsed_seconds": round(perf_counter() - started, 4),
                             "scanned": result["scanned"],
                             "target_found": [item["evidence_id"] for item in result["evidence"]] == ["target"],
                             "hits": result["hits"]})
        finally:
            engine.dispose()
    return {"database": "in_memory_synthetic", "rows": rows,
            "limitations": "Single local run, no concurrency, disk, or service overhead; latency is not a production SLO."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100, 1000, 5000])
    args = parser.parse_args()
    print(json.dumps(benchmark(args.sizes), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
