"""The scheduler: one entry per resource, shared by every control, read one at a time (constitution II).

- A resource is read only while a visible control subscribes to it, and never sooner than 60 s after its last
  attempt (FR-007, FR-008).
- A new subscription waits SETTLE seconds before its first read, so a fast series of knob turns reads only the
  period left showing (spec story 2).
- After a failure the next read waits 60, 120, 240, 480 then 900 s (from the start of the failed read). A
  Retry-After the service sent holds every resource, not only the one that got it (the proxy's limit is per client),
  from when its answer arrived, for at most an hour (FR-009). The last reading stays, marked failed. A wake-up may cut
  the back-off short, never a Retry-After.
- ETag and Last-Modified of a good answer are sent back; 304 keeps the reading.

One worker thread does every read. Subscribers are told (on that thread) after each read of one of their resources.
"""

from __future__ import annotations

import datetime as dt
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from ..domain.backoff import INTERVAL, MAX_RETRY_AFTER, delay_after, retry_after_seconds
from ..domain.stats import Count, Resource, Series
from .ports import Clock, FetchFailed, Log, StatsSource

SETTLE = 0.6  # seconds a new subscription waits before its first read
IDLE = 3600.0  # the longest the worker sleeps when nothing is due (any change wakes it)


@dataclass
class _Entry:
    resource: Resource
    reading: Count | Series | None = None
    read_at: dt.datetime | None = None  # wall clock: an age must count the time the computer slept (macOS)
    last_attempt: float | None = None
    last_attempt_wall: dt.datetime | None = None
    failures: int = 0
    failed: bool = False
    next_due: float = 0.0  # the back-off: the next read after a success or a failure
    etag: str | None = None
    last_modified: str | None = None
    subscribers: set[str] = field(default_factory=set)
    subscribed_at: float = 0.0

    def ready_at(self, settle: float, retry_until: float = 0.0) -> float:
        ready = max(self.next_due, retry_until, self.subscribed_at + settle)
        if self.last_attempt is not None:
            ready = max(ready, self.last_attempt + INTERVAL)
        return ready


@dataclass(frozen=True)
class View:
    """What a control may show of a resource."""

    reading: Count | Series | None
    failed: bool  # the last attempt failed
    age: float | None  # seconds since the last good reading


class Scheduler:
    def __init__(self, source: StatsSource, clock: Clock, log: Log, settle: float = SETTLE):
        self._source = source
        self._clock = clock
        self._log = log
        self._settle = settle
        self._lock = threading.Lock()
        self._entries: dict[str, _Entry] = {}
        self._retry_until = 0.0  # a wait the service asked for (Retry-After): every resource; a wake-up keeps it
        self._subscribers: dict[str, tuple[frozenset[str], Callable[[], None]]] = {}
        self._changed = threading.Event()
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    # --- subscriptions (any thread) ---
    def subscribe(self, subscriber: str, resources: Iterable[Resource], on_change: Callable[[], None]) -> None:
        """Make `resources` the set `subscriber` follows (replacing the previous set)."""
        now = self._clock.monotonic()
        with self._lock:
            keys = set()
            for resource in resources:
                entry = self._entries.setdefault(resource.key, _Entry(resource))
                if not entry.subscribers:
                    entry.subscribed_at = now
                entry.subscribers.add(subscriber)
                keys.add(resource.key)
            previous = self._subscribers.get(subscriber)
            for key in (previous[0] if previous else frozenset()) - keys:
                self._entries[key].subscribers.discard(subscriber)
            self._subscribers[subscriber] = (frozenset(keys), on_change)
        self._changed.set()

    def unsubscribe(self, subscriber: str) -> None:
        with self._lock:
            keys, _ = self._subscribers.pop(subscriber, (frozenset(), None))
            for key in keys:
                self._entries[key].subscribers.discard(subscriber)
        self._changed.set()

    def view(self, resource: Resource) -> View:
        now = self._clock.now()
        with self._lock:
            entry = self._entries.get(resource.key)
            if entry is None:
                return View(None, False, None)
            age = None if entry.read_at is None else max(0.0, (now - entry.read_at).total_seconds())
            return View(entry.reading, entry.failed, age)

    def wake(self) -> None:
        """The computer woke up: read every subscribed resource as soon as its minute and any Retry-After allow.

        The minute is judged by the wall clock here: on macOS the monotonic clock stands still while the computer
        sleeps, so it alone would hold a read back for up to a minute after a long sleep."""
        now, wall = self._clock.monotonic(), self._clock.now()
        with self._lock:
            for entry in self._entries.values():
                entry.next_due = min(entry.next_due, now)
                slept_through = entry.last_attempt_wall and (wall - entry.last_attempt_wall).total_seconds() >= INTERVAL
                if slept_through and entry.last_attempt is not None:
                    entry.last_attempt = min(entry.last_attempt, now - INTERVAL)
        self._changed.set()

    # --- reading ---
    def next_wake(self) -> float | None:
        """When the next read may start, or None when nothing is subscribed."""
        with self._lock:
            times = [e.ready_at(self._settle, self._retry_until) for e in self._entries.values() if e.subscribers]
        return min(times) if times else None

    def run_once(self) -> bool:
        """Read the most overdue resource, if one is due; whether a read was made."""
        now = self._clock.monotonic()
        with self._lock:
            due = [(e.ready_at(self._settle, self._retry_until), k) for k, e in self._entries.items() if e.subscribers]
            due = [item for item in due if item[0] <= now]
            if not due:
                return False
            entry = self._entries[min(due)[1]]
            entry.last_attempt = now
            entry.last_attempt_wall = self._clock.now()
            has_reading = entry.reading is not None
            etag, last_modified = (entry.etag, entry.last_modified) if has_reading else (None, None)
        try:
            fetched = self._source.fetch(entry.resource, etag, last_modified)
            if fetched.reading is None and not has_reading:
                raise FetchFailed("not modified, but nothing was read before")
            failure = None
        except FetchFailed as e:
            failure = e
        except Exception as e:  # a bug in an adapter must not stop the worker: count it as a failed read
            failure = FetchFailed(type(e).__name__)
        with self._lock:
            if failure is None:
                self._succeeded(entry, fetched, now)
            else:
                self._failed(entry, failure, now)
            listeners = [self._subscribers[s][1] for s in entry.subscribers if s in self._subscribers]
        for listener in listeners:
            try:
                listener()
            except Exception as e:
                self._log.error(f"a control failed to redraw after {entry.resource.key}: {e!r}")
        return True

    def _succeeded(self, entry: _Entry, fetched, started: float) -> None:
        result = "ok" if fetched.reading is not None else "not modified"
        self._log.info(f"read {entry.resource.key}: {result} in {self._clock.monotonic() - started:.2f} s")
        if entry.failures:
            self._log.info(f"{entry.resource.key} recovered after {entry.failures} failed read(s)")
        if fetched.reading is not None:
            entry.reading = fetched.reading
            entry.etag, entry.last_modified = fetched.etag, fetched.last_modified
        entry.read_at = self._clock.now()
        entry.failures = 0
        entry.failed = False
        entry.next_due = started + INTERVAL

    def _failed(self, entry: _Entry, failure: FetchFailed, started: float) -> None:
        retry_after = retry_after_seconds(failure.retry_after, self._clock.now())
        answered = self._clock.monotonic()
        entry.failures += 1
        entry.failed = True
        entry.next_due = started + delay_after(entry.failures)
        if retry_after is not None:
            self._retry_until = max(self._retry_until, answered + min(retry_after, MAX_RETRY_AFTER))
        wait = max(0.0, entry.ready_at(self._settle, self._retry_until) - answered)
        self._log.warning(f"{entry.resource.key}: {failure.reason}; next try in {wait:.0f} s")

    # --- the worker thread ---
    def start(self) -> None:
        self._stopping.clear()
        self._thread = threading.Thread(target=self._run, name="d-party-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        self._changed.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stopping.is_set():
            self._changed.clear()
            try:
                if self.run_once():
                    continue
            except Exception as e:  # pragma: no cover - run_once catches what it can; keep the worker alive
                self._log.error(f"scheduler: {e!r}")
            wake = self.next_wake()
            timeout = IDLE if wake is None else max(0.0, wake - self._clock.monotonic())
            self._clock.wait(self._changed, timeout)
