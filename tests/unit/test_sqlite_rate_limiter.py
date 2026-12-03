"""Tests for the shared SQLite sliding-window limiter."""

from recalltrace.reliability.security import SqliteRateLimiter


def test_sqlite_limiter_enforces_a_shared_window(tmp_path):
    limiter = SqliteRateLimiter(tmp_path / "rate-limit.db")
    assert limiter.allow("client", 2) == (True, 0)
    assert limiter.allow("client", 2) == (True, 0)
    allowed, retry_after = limiter.allow("client", 2)
    assert allowed is False
    assert retry_after >= 1


def test_sqlite_limiter_separates_keys_and_can_reset(tmp_path):
    limiter = SqliteRateLimiter(tmp_path / "rate-limit.db")
    assert limiter.allow("a", 1)[0] is True
    assert limiter.allow("a", 1)[0] is False
    # A different key has its own window.
    assert limiter.allow("b", 1)[0] is True
    limiter.reset()
    assert limiter.allow("a", 1)[0] is True


def test_sqlite_limiter_persists_across_instances(tmp_path):
    path = tmp_path / "rate-limit.db"
    first = SqliteRateLimiter(path)
    assert first.allow("client", 1)[0] is True
    # A second instance sees the same rows, so the limit is shared.
    second = SqliteRateLimiter(path)
    assert second.allow("client", 1)[0] is False
