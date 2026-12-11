"""In-memory sliding-window rate limiter.

Per-process only: fine for a single instance. Move to Redis before running
more than one worker or instance.
"""

import threading
import time
from collections import defaultdict, deque

# Prune empty buckets once this many keys exist, so memory can't grow forever.
PRUNE_THRESHOLD = 1024


class InMemoryRateLimiter:
    """Thread-safe sliding window keyed by (scope, key)."""

    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(
        self,
        scope: str,
        key: str,
        max_requests: int,
        window_seconds: int,
        now: float | None = None,
    ) -> bool:
        """Record a request and return whether it is within the limit."""
        current = time.monotonic() if now is None else now
        cutoff = current - window_seconds
        with self._lock:
            timestamps = self._buckets[(scope, key)]
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= max_requests:
                return False
            timestamps.append(current)
            if len(self._buckets) > PRUNE_THRESHOLD:
                self._prune(cutoff)
            return True

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _prune(self, cutoff: float) -> None:
        stale = [k for k, ts in self._buckets.items() if not ts or ts[-1] <= cutoff]
        for key in stale:
            del self._buckets[key]


rate_limiter = InMemoryRateLimiter()
