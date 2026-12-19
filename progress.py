"""A small terminal progress bar, with no extra dependencies."""

from __future__ import annotations

import sys


class ProgressBar:
    """Use as a context manager and call `update(done, total)`.

    When the output is not a terminal (e.g. redirected to a file), only the
    final line is written.
    """

    WIDTH = 30

    def __init__(self, label: str, stream=None) -> None:
        self._label = label
        self._stream = stream or sys.stdout
        self._live = self._stream.isatty()
        self._done = 0
        self._total = 0
        self._last_line = ""

    def __enter__(self) -> ProgressBar:
        if self._live:
            self._draw()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is None:
            self._total = self._done  # finished, even if PSN announced a different total
            self._draw(finished=True)
        if self._live or exc_type is None:
            self._stream.write("\n")
            self._stream.flush()

    def update(self, done: int, total: int) -> None:
        self._done = done
        self._total = max(total, done)
        if self._live:
            self._draw()

    def _draw(self, finished: bool = False) -> None:
        fraction = 1.0 if finished else (self._done / self._total if self._total else 0.0)
        filled = int(self.WIDTH * fraction)
        bar = "█" * filled + "░" * (self.WIDTH - filled)
        count = f"{self._done}/{self._total}" if self._total or finished else "waiting for PSN..."
        line = f"{self._label:<10} [{bar}] {int(fraction * 100):3d}%  {count}"
        if line == self._last_line:
            return
        padding = " " * (len(self._last_line) - len(line))
        self._stream.write(("\r" if self._live else "") + line + padding)
        self._stream.flush()
        self._last_line = line
