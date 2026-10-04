from scripts.benchmark_retrieval import benchmark


def test_benchmark_reports_relevance_without_asserting_machine_speed():
    report = benchmark([100, 1000])
    assert [row["notes"] for row in report["rows"]] == [100, 1000]
    assert all(row["target_found"] and row["hits"] == 1 for row in report["rows"])
    assert all(row["elapsed_seconds"] >= 0 for row in report["rows"])
