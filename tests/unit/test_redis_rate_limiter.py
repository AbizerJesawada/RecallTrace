"""Tests for the optional cluster-wide Redis rate limiter."""

import pytest
import fakeredis

from recalltrace.reliability import security
from recalltrace.reliability.security import RedisRateLimiter


def make_limiter(prefix: str = "recalltrace:test:") -> RedisRateLimiter:
    client = fakeredis.FakeRedis(decode_responses=True)
    return RedisRateLimiter("redis://unused", prefix=prefix, client=client)


def test_redis_limiter_enforces_a_shared_window():
    limiter = make_limiter()
    assert limiter.allow("client", 2) == (True, 0)
    assert limiter.allow("client", 2) == (True, 0)
    allowed, retry_after = limiter.allow("client", 2)
    assert allowed is False
    assert retry_after >= 1


def test_redis_limiter_separates_keys_and_can_reset():
    limiter = make_limiter()
    assert limiter.allow("a", 1)[0] is True
    assert limiter.allow("a", 1)[0] is False
    assert limiter.allow("b", 1)[0] is True
    limiter.reset()
    assert limiter.allow("a", 1)[0] is True


def test_redis_limiter_is_shared_across_instances_on_one_server():
    server = fakeredis.FakeServer()
    first = RedisRateLimiter(
        "redis://unused",
        prefix="recalltrace:shared:",
        client=fakeredis.FakeRedis(server=server, decode_responses=True),
    )
    second = RedisRateLimiter(
        "redis://unused",
        prefix="recalltrace:shared:",
        client=fakeredis.FakeRedis(server=server, decode_responses=True),
    )
    assert first.allow("client", 1)[0] is True
    assert second.allow("client", 1)[0] is False


def test_active_rate_limiter_selects_and_caches_redis(monkeypatch):
    created = []

    class FakeRedisLimiter:
        def __init__(self, url, *, prefix):
            created.append((url, prefix))

    security._REDIS_LIMITERS.clear()
    monkeypatch.setattr(security, "RedisRateLimiter", FakeRedisLimiter)
    monkeypatch.setenv("RECALLTRACE_RATE_LIMIT_BACKEND", "redis")
    monkeypatch.setenv("RECALLTRACE_REDIS_URL", "rediss://cache.example:6379/0")
    monkeypatch.setenv("RECALLTRACE_REDIS_PREFIX", "recalltrace:custom:")
    first = security.active_rate_limiter()
    second = security.active_rate_limiter()
    assert first is second
    assert created == [("rediss://cache.example:6379/0", "recalltrace:custom:")]
    security._REDIS_LIMITERS.clear()


def test_active_rate_limiter_rejects_unknown_backend(monkeypatch):
    monkeypatch.setenv("RECALLTRACE_RATE_LIMIT_BACKEND", "redsi")
    with pytest.raises(ValueError, match="Unsupported"):
        security.active_rate_limiter()
