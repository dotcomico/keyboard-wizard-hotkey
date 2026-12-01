"""Tests for show_request, using real named events under a per-test name."""

from __future__ import annotations

import threading
import uuid

from kbwizard.win32 import show_request


def _unique_name() -> str:
    return f"Local\\KeyboardWizardTest-{uuid.uuid4()}"


def test_request_without_a_listener_returns_false():
    assert show_request.request_show(_unique_name()) is False


def test_request_reaches_the_listener():
    name = _unique_name()
    received = threading.Event()
    show_request.listen(received.set, name)

    assert show_request.request_show(name) is True
    assert received.wait(timeout=2.0)


def test_listener_survives_a_failing_handler():
    name = _unique_name()
    calls: list[int] = []
    second = threading.Event()

    def handler() -> None:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")
        second.set()

    show_request.listen(handler, name)
    show_request.request_show(name)
    # Auto-reset event: wait for the first wake to be consumed before signalling again.
    for _ in range(200):
        if calls:
            break
        threading.Event().wait(0.01)
    show_request.request_show(name)

    assert second.wait(timeout=2.0)
