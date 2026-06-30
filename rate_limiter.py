"""
Rate Limiter — Sliding Window Counter
=======================================
In-memory per-user-per-endpoint rate limiter implementing the
Sliding Window Counter algorithm described in planning.md.

Algorithm:
  Tracks two integers per key (prev_count, curr_count) plus a
  window_start timestamp. On each request:
    1. Roll the window over if needed (prev=curr, curr=0).
    2. Compute weighted_count = (prev * overlap) + curr
       where overlap = remaining_fraction_of_current_window.
    3. Allow if weighted_count < limit, else return 429.

Limits (from spec):
  POST /submit             → 10 req / 60 s
  GET  /status/<id>        → 30 req / 60 s
  POST /appeal             → 3  req / 60 s

Key format: "<user_id>:<endpoint>"
"""

import threading
import time

WINDOW_SECONDS = 60

LIMITS: dict[str, int] = {
    "submit": 10,
    "status": 30,
    "appeal": 3,
}


class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._store: dict[str, dict] = {}
        self._lock = threading.Lock()

    def check(self, user_id: str, endpoint: str) -> tuple[bool, int]:
        """
        Check whether the request is within the rate limit.

        Parameters
        ----------
        user_id  : str  — the user making the request
        endpoint : str  — one of "submit" | "status" | "appeal"

        Returns
        -------
        (allowed: bool, retry_after: int)
          allowed      — True if the request should proceed
          retry_after  — seconds to wait before retrying (0 if allowed)
        """
        limit = LIMITS.get(endpoint, 10)
        key = f"{user_id}:{endpoint}"
        now = time.time()

        with self._lock:
            if key not in self._store:
                self._store[key] = {
                    "prev_count": 0,
                    "curr_count": 0,
                    "window_start": now,
                }

            entry = self._store[key]

            # Roll the window over if the current window has expired
            if now >= entry["window_start"] + WINDOW_SECONDS:
                entry["prev_count"] = entry["curr_count"]
                entry["curr_count"] = 0
                entry["window_start"] = now

            time_into_window = now - entry["window_start"]
            overlap = (WINDOW_SECONDS - time_into_window) / WINDOW_SECONDS
            weighted_count = (entry["prev_count"] * overlap) + entry["curr_count"]

            if weighted_count < limit:
                entry["curr_count"] += 1
                return True, 0

            retry_after = int(WINDOW_SECONDS - time_into_window) + 1
            return False, retry_after


# Singleton used by app.py
limiter = SlidingWindowRateLimiter()
