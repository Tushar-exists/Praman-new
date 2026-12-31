import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager

from .problem import Problem


class Limiter:
    """Counts recent calls in memory. A restart forgets them, which is fine for one server."""

    def __init__(self):
        self._calls: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def count(self, who: str, most: int, seconds: float, message: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._calls) > 10_000:
                self._calls = defaultdict(deque, {w: c for w, c in self._calls.items() if c})
            calls = self._calls[who]
            while calls and calls[0] < now - seconds:
                calls.popleft()
            if len(calls) >= most:
                raise Problem(429, message)
            calls.append(now)


class Room:
    """How much work a server takes on at once. Past that it says so at once, because a question
    that waits for minutes looks like a server that is broken."""

    def __init__(self, places: int):
        self._places = threading.Semaphore(places)

    @contextmanager
    def enter(self):
        if not self._places.acquire(blocking=False):
            raise Problem(503, "Many people are asking right now. Try again in a minute.")
        try:
            yield
        finally:
            self._places.release()
