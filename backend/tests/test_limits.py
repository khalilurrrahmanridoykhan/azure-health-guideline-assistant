"""Phase 3 required checks: both limits (per-IP and daily)."""

import datetime

import pytest

from backend.app.config import get_settings
from backend.app.db import connect_with_vector
from backend.app.limits import PerIpRateLimiter, check_and_increment_daily_usage


def test_per_ip_limiter_allows_up_to_the_cap():
    limiter = PerIpRateLimiter(max_requests=10, window_seconds=60.0)
    now = 1000.0
    for _ in range(10):
        assert limiter.allow("1.2.3.4", now=now) is True
    assert limiter.allow("1.2.3.4", now=now) is False


def test_per_ip_limiter_is_per_key():
    limiter = PerIpRateLimiter(max_requests=1, window_seconds=60.0)
    now = 1000.0
    assert limiter.allow("1.2.3.4", now=now) is True
    assert limiter.allow("5.6.7.8", now=now) is True  # different IP, own budget
    assert limiter.allow("1.2.3.4", now=now) is False


def test_per_ip_limiter_window_slides():
    limiter = PerIpRateLimiter(max_requests=1, window_seconds=60.0)
    assert limiter.allow("1.2.3.4", now=1000.0) is True
    assert limiter.allow("1.2.3.4", now=1010.0) is False  # still inside the window
    assert limiter.allow("1.2.3.4", now=1061.0) is True  # window has slid past


@pytest.fixture
def db_conn():
    settings = get_settings()
    conn = connect_with_vector(settings)
    conn.execute("DELETE FROM daily_usage")
    conn.commit()
    yield conn
    conn.execute("DELETE FROM daily_usage")
    conn.commit()
    conn.close()


def test_daily_limit_allows_up_to_the_cap(db_conn):
    today = datetime.date(2026, 1, 1)
    for _ in range(5):
        assert check_and_increment_daily_usage(db_conn, limit=5, today=today) is True
    assert check_and_increment_daily_usage(db_conn, limit=5, today=today) is False


def test_daily_limit_is_per_day(db_conn):
    day1 = datetime.date(2026, 1, 1)
    day2 = datetime.date(2026, 1, 2)
    assert check_and_increment_daily_usage(db_conn, limit=1, today=day1) is True
    assert check_and_increment_daily_usage(db_conn, limit=1, today=day1) is False
    assert check_and_increment_daily_usage(db_conn, limit=1, today=day2) is True  # fresh day


def test_daily_limit_survives_a_new_connection(db_conn):
    """Stands in for surviving a process restart (e.g. scale-to-zero):
    the count must live in the DB, not in memory.
    """
    today = datetime.date(2026, 1, 1)
    assert check_and_increment_daily_usage(db_conn, limit=1, today=today) is True

    settings = get_settings()
    fresh_conn = connect_with_vector(settings)
    try:
        assert check_and_increment_daily_usage(fresh_conn, limit=1, today=today) is False
    finally:
        fresh_conn.close()
