"""Slow work that runs behind the page: test runs, suggestions and graph builds. One at a time."""

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import uuid4

from .problem import Problem

log = logging.getLogger("praman")
KEEP_SECONDS = 3600  # how long a finished job can still be seen


class Cancelled(Exception):
    pass


@dataclass
class Job:
    key_id: str
    kind: str
    total: int
    id: str = field(default_factory=lambda: uuid4().hex)
    state: str = "waiting"  # then running, and then done, failed or cancelled
    done: int = 0
    error: str | None = None
    ended: float | None = None
    cancelled: bool = False

    def step(self) -> None:
        """Called after each piece of work. This is also where a cancelled job stops."""
        if self.cancelled:
            raise Cancelled
        self.done += 1


class Jobs:
    def __init__(self):
        self._jobs: dict[str, Job] = {}
        self._queue: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        threading.Thread(target=self._work, daemon=True).start()

    def start(self, key_id: str, kind: str, total: int, work: Callable[[Job], None]) -> dict:
        with self._lock:
            self._jobs = {i: j for i, j in self._jobs.items() if not _old(j)}
            if any(j.key_id == key_id and not j.ended for j in self._jobs.values()):
                raise Problem(409, "Something is already running for this key. Wait or stop it.")
            job = Job(key_id, kind, total)
            self._jobs[job.id] = job
        self._queue.put((job, work))
        return describe(job)

    def of(self, key_id: str) -> list[dict]:
        with self._lock:
            return [describe(job) for job in self._jobs.values() if job.key_id == key_id]

    def cancel(self, key_id: str, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job.key_id != key_id:
                return False
            job.cancelled = True
            return True

    def _work(self) -> None:
        while True:
            job, work = self._queue.get()
            job.state = "running"
            try:
                if job.cancelled:
                    raise Cancelled
                work(job)
                job.state = "done"
            except Cancelled:
                job.state = "cancelled"
            except Problem as problem:
                job.state, job.error = "failed", problem.message
            except Exception as error:  # the worker has to survive any job
                job.state, job.error = "failed", "Something went wrong on the server."
                # Only the type: the message could hold a question or a model key.
                log.error("job=%s failed with %s", job.kind, type(error).__name__)
            job.ended = time.time()


def _old(job: Job) -> bool:
    return bool(job.ended) and job.ended < time.time() - KEEP_SECONDS


def describe(job: Job) -> dict:
    return {name: getattr(job, name) for name in ("id", "kind", "state", "done", "total", "error")}
