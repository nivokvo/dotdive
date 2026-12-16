"""At-most-once claim within one in-memory process.

A small, self-contained model of the rule the project uses for remote actions:
a job is handed out at most once, it has one absolute deadline, and an outcome
that cannot be proven stays "unknown" instead of being retried.

Outcomes:
  result   - the worker answered with the right claim token before the deadline
  expired  - nobody claimed the job before the deadline, so no effect happened
  unknown  - a worker claimed the job but no valid answer arrived in time;
             an effect may or may not have happened, so it is never retried
  refused  - the queue was full, no effect happened

No restart durability and no proof of an external effect.
Standard library only. No network, no files.
"""
import collections
import hmac
import re
import secrets
import threading
import time

MAX_OUTSTANDING = 64
MIN_LEFT_S = 0.05
MAX_WAIT_S = 120.0
_CLAIM = re.compile(r"[0-9a-f]{32}")

def _wait(v, minimum):
    if type(v) not in (int, float) or not minimum <= v <= MAX_WAIT_S:
        raise ValueError("wait must be a finite number in the accepted range")
    return v


class _Job:
    __slots__ = ("id", "payload", "deadline", "state", "claim", "answer", "done")

    def __init__(self, payload, deadline):
        self.id = secrets.token_hex(8)
        self.payload, self.deadline = payload, deadline
        self.state, self.claim, self.answer = "queued", None, None
        self.done = threading.Event()


class Broker:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._ready = threading.Condition(self._lock)
        self._queue = collections.deque()
        self._jobs = {}

    def submit(self, payload, timeout_s):
        """Enqueue once, wait once until the deadline, return the outcome."""
        job = _Job(payload, self._clock() + _wait(timeout_s, MIN_LEFT_S))
        with self._lock:
            if len(self._jobs) >= MAX_OUTSTANDING:
                return {"state": "refused"}
            self._jobs[job.id] = job
            self._queue.append(job)
            self._ready.notify()
        job.done.wait(max(0.0, job.deadline - self._clock()))   # the lock is not held while waiting
        with self._lock:
            if job.state == "queued":
                job.state = "expired"
                self._queue.remove(job)
            elif job.state == "claimed":
                job.state = "unknown"
            del self._jobs[job.id]
            out = {"state": job.state}
            if job.state == "result":
                out["answer"] = job.answer
            return out

    def next(self, wait_s):
        """A worker takes the oldest job. The job leaves the queue for good."""
        end = self._clock() + _wait(wait_s, 0)
        with self._ready:
            while True:
                now = self._clock()
                while self._queue:
                    job = self._queue.popleft()
                    if job.deadline - now < MIN_LEFT_S:
                        job.state = "expired"
                        job.done.set()
                        continue
                    job.state, job.claim = "claimed", secrets.token_hex(16)
                    return {"id": job.id, "claim": job.claim, "payload": job.payload}
                if now >= end:
                    return None
                self._ready.wait(end - now)

    def answer(self, job_id, claim, value):
        """Accepted only for the current claim, only once, only before the deadline."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.state != "claimed" or type(claim) is not str or not _CLAIM.fullmatch(claim):
                return False
            if not hmac.compare_digest(job.claim.encode(), claim.encode()):
                return False
            if self._clock() >= job.deadline:
                job.state = "unknown"
                job.done.set()
                return False
            job.state, job.answer = "result", value
            job.done.set()
            return True
