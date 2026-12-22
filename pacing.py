"""Pacing of the requests to PlayStation, shared by every thread and every run.

PSNAWP describes the limit as 300 requests every 15 minutes and, by default,
sends one every 3 seconds. Here the total is the same, but the requests may be
close together. The times of the last requests are kept in a small file, so that
closing and opening the program does not start a new allowance.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

MAX_REQUESTS = 300
WINDOW = 15 * 60  # seconds
MIN_GAP = 0.25  # seconds between two requests
# After PlayStation complains: a pause, and then PSNAWP's own pace.
BACK_OFF_PAUSE = 60
BACK_OFF_GAP = 3


class Cancelled(Exception):
    """The user cancelled the search."""


def _default_file() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or tempfile.gettempdir()
    return Path(base) / "psn-exporter" / "requests.sqlite"


class Pacer:
    """Replaces PSNAWP's limiter: it calls `try_acquire` before each request."""

    def __init__(self, file: Path | str | None = None) -> None:
        self._lock = threading.Lock()
        self._cancelled = threading.Event()
        self._gap = MIN_GAP
        self._paused_until = 0.0
        self._waiting_until = 0.0
        self._db = self._open(file if file is not None else _default_file())

    @staticmethod
    def _open(file: Path | str) -> sqlite3.Connection:
        """Open the file or, if that is not possible, count only this run's requests."""
        for target in (file, ":memory:"):
            db = None
            try:
                if target != ":memory:":
                    Path(target).parent.mkdir(parents=True, exist_ok=True)
                db = sqlite3.connect(target, check_same_thread=False, isolation_level=None, timeout=5)
                # Without waiting for the disk at each request, which takes long on Windows.
                db.execute("PRAGMA journal_mode = WAL")
                db.execute("PRAGMA synchronous = NORMAL")
                db.execute("CREATE TABLE IF NOT EXISTS requests (sent REAL NOT NULL)")
                return db
            except (OSError, sqlite3.Error):
                if db is not None:
                    db.close()
        raise RuntimeError("SQLite is not available")

    def cancel(self) -> None:
        """Make every request that has not been sent yet raise `Cancelled`."""
        self._cancelled.set()

    def back_off(self) -> None:
        """Slow down for the rest of this run, after PlayStation refused a request."""
        with self._lock:
            self._gap = BACK_OFF_GAP
            self._paused_until = time.time() + BACK_OFF_PAUSE

    def seconds_waiting(self) -> int:
        """How long until the next request, when it is being held back."""
        return max(0, round(self._waiting_until - time.time()))

    def try_acquire(self, name: str = "", *_, **__) -> bool:
        while True:
            if self._cancelled.is_set():
                raise Cancelled
            with self._lock:
                delay = self._reserve()
                self._waiting_until = time.time() + delay
            if not delay:
                return True
            # In short steps, so that a pause started meanwhile is respected.
            self._cancelled.wait(min(delay, 1))

    def _reserve(self) -> float:
        """Register a request and return 0, or return how many seconds are missing."""
        now = time.time()
        if now < self._paused_until:
            return self._paused_until - now
        self._db.execute("BEGIN IMMEDIATE")
        try:
            # Times in the future mean that the clock was set back.
            self._db.execute("DELETE FROM requests WHERE sent <= ? OR sent > ?", (now - WINDOW, now))
            count, first, last = self._db.execute("SELECT COUNT(*), MIN(sent), MAX(sent) FROM requests").fetchone()
            delay = 0.0
            if count:
                delay = max(0.0, last + self._gap - now)
                if count >= MAX_REQUESTS:
                    delay = max(delay, first + WINDOW - now)
            if not delay:
                self._db.execute("INSERT INTO requests VALUES (?)", (now,))
        finally:
            self._db.execute("COMMIT")
        return delay

    def close(self) -> None:
        with self._lock:
            self._db.close()
