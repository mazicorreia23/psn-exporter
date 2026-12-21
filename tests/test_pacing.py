import threading
import time

import pytest

import pacing
from pacing import Cancelled, Pacer


class Clock:
    def __init__(self, monkeypatch):
        self.now = 1_000_000.0
        monkeypatch.setattr(pacing.time, "time", lambda: self.now)


def test_never_more_than_the_limit_in_any_window_even_after_reopening(monkeypatch, tmp_path):
    clock = Clock(monkeypatch)
    sent = []
    for _ in range(3):  # three runs of the program, one after the other
        pacer = Pacer(tmp_path / "requests.sqlite")
        for _ in range(250):
            while delay := pacer._reserve():
                clock.now += delay
            sent.append(clock.now)
        pacer.close()
    assert all(b - a >= pacing.WINDOW - 0.01 for a, b in zip(sent, sent[pacing.MAX_REQUESTS:]))
    assert all(b - a >= pacing.MIN_GAP - 0.01 for a, b in zip(sent, sent[1:]))
    assert sent[-1] - sent[0] < 2 * pacing.WINDOW + 60


def test_a_refused_request_brings_a_pause_and_a_slower_pace(monkeypatch):
    clock = Clock(monkeypatch)
    pacer = Pacer(":memory:")
    assert pacer._reserve() == 0
    pacer.back_off()
    assert pacer._reserve() == pacing.BACK_OFF_PAUSE
    clock.now += pacing.BACK_OFF_PAUSE
    assert pacer._reserve() == 0
    assert pacer._reserve() == pacing.BACK_OFF_GAP


def test_cancelling_wakes_up_a_waiting_request(monkeypatch):
    monkeypatch.setattr(pacing, "MIN_GAP", 600)
    pacer = Pacer(":memory:")
    pacer.try_acquire()
    threading.Timer(0.1, pacer.cancel).start()
    start = time.monotonic()
    with pytest.raises(Cancelled):
        pacer.try_acquire()
    assert time.monotonic() - start < 2


def test_works_without_a_writable_folder(tmp_path):
    (tmp_path / "file").write_text("")
    pacer = Pacer(tmp_path / "file" / "requests.sqlite")
    assert pacer.try_acquire()
