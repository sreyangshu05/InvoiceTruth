from sqlalchemy import create_engine

from invoicetruth.auth.rate_limit import AuthenticationRateLimiter


def test_local_auth_rate_limiter_enforces_a_fixed_window_budget() -> None:
    engine = create_engine("sqlite+pysqlite://")
    limiter = AuthenticationRateLimiter(
        engine,
        secret="test-only-secret",
        allow_local_fallback=True,
    )
    try:
        assert limiter.allow("auth-login:127.0.0.1", limit=2, window_seconds=60)
        assert limiter.allow("auth-login:127.0.0.1", limit=2, window_seconds=60)
        assert not limiter.allow("auth-login:127.0.0.1", limit=2, window_seconds=60)
        assert limiter.allow("auth-callback:127.0.0.1", limit=2, window_seconds=60)
    finally:
        engine.dispose()


def test_local_rate_limit_reports_only_the_first_denial_in_a_window() -> None:
    engine = create_engine("sqlite+pysqlite://")
    limiter = AuthenticationRateLimiter(
        engine,
        secret="test-only-secret",
        allow_local_fallback=True,
    )
    try:
        assert limiter.check("auth-login:127.0.0.1", limit=1, window_seconds=60).allowed
        first_denial = limiter.check("auth-login:127.0.0.1", limit=1, window_seconds=60)
        later_denial = limiter.check("auth-login:127.0.0.1", limit=1, window_seconds=60)
        assert not first_denial.allowed
        assert first_denial.first_denial_in_window
        assert not later_denial.allowed
        assert not later_denial.first_denial_in_window
    finally:
        engine.dispose()
