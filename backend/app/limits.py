import datetime
import time
from collections import defaultdict

import psycopg

PER_IP_MAX_REQUESTS = 10
PER_IP_WINDOW_SECONDS = 60.0


class PerIpRateLimiter:
    """Sliding window, in memory. Resets if the process restarts (e.g. the
    app scales to zero) - acceptable for a short per-minute window; only
    the daily limit needs to survive that (see daily_usage in the DB).
    """

    def __init__(
        self, max_requests: int = PER_IP_MAX_REQUESTS, window_seconds: float = PER_IP_WINDOW_SECONDS
    ):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        window_start = now - self.window_seconds
        recent = [t for t in self._hits[key] if t > window_start]
        allowed = len(recent) < self.max_requests
        if allowed:
            recent.append(now)
        self._hits[key] = recent
        return allowed


def check_and_increment_daily_usage(
    conn: psycopg.Connection, limit: int, today: datetime.date | None = None
) -> bool:
    """Atomically count today's question against the daily cap. The
    attempt itself is always counted (matches "per IP and daily limit"
    being checked before answering); returns whether this request is
    still within the limit.
    """
    today = today or datetime.date.today()
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO daily_usage (day, question_count) VALUES (%s, 1)
            ON CONFLICT (day) DO UPDATE SET question_count = daily_usage.question_count + 1
            RETURNING question_count
            """,
            (today,),
        )
        row = cur.fetchone()
        assert row is not None
        count = row[0]
    conn.commit()
    return count <= limit
