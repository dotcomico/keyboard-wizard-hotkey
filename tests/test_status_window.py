"""Tests for the status window: its bundled images and a short real Tk run."""

from __future__ import annotations

import threading

import pytest

from kbwizard.app import resources, status_window
from kbwizard.app.config import Config
from kbwizard.app.status_window import StatusWindow, problem_for_unavailable_hotkey


@pytest.fixture
def config(tmp_path, monkeypatch):
    path = tmp_path / "KeyboardWizard" / "config.json"
    monkeypatch.setattr(Config, "config_path", staticmethod(lambda: path))
    return Config.load()


def test_window_images_exist_in_dev_layout():
    assert resources.LOGO_PATH.exists()
    assert resources.TRAY_GUIDE_PATH.exists()
    assert resources.DEMO_GIF_PATH.exists()


def test_quit_requested_before_run_ends_run_immediately(config):
    window = StatusWindow(config, "Ctrl+Alt+W")
    window.request_quit()
    window.run()  # must return, not block


def test_window_shows_states_from_another_thread_then_quits(config):
    """Every public call comes from a non-Tk thread, as the tray and hotkey do."""
    window = StatusWindow(config, "Ctrl+Alt+W")

    def drive() -> None:
        window.show()
        window.set_running()
        window.set_problem(*problem_for_unavailable_hotkey("Ctrl+Alt+W"))
        threading.Event().wait(0.5)  # let a few polls and GIF frames run
        window.request_quit()

    threading.Thread(target=drive, daemon=True).start()
    window.run()


def test_quit_still_works_after_a_command_raised(config, monkeypatch):
    """A failing command must not stop polling, or Quit is never seen and run() hangs."""
    window = StatusWindow(config, "Ctrl+Alt+W")
    render_state = window._render_state

    def render_fails_when_running(state, message, hint) -> None:
        if state == "running":
            raise RuntimeError("render failed")
        render_state(state, message, hint)

    monkeypatch.setattr(window, "_render_state", render_fails_when_running)

    def drive() -> None:
        window.set_running()
        threading.Event().wait(0.3)
        window.request_quit()

    threading.Thread(target=drive, daemon=True).start()
    window.run()


class _FakeVar:
    def __init__(self, value: bool) -> None:
        self.value = value

    def get(self) -> bool:
        return self.value

    def set(self, value: bool) -> None:
        self.value = value


class _FakeWidget:
    def configure(self, **kwargs) -> None:
        pass

    def pack(self, **kwargs) -> None:
        pass

    def pack_forget(self) -> None:
        pass


def _window_with_fake_checkbox(config, on_startup_changed) -> StatusWindow:
    window = StatusWindow(config, "Ctrl+Alt+W", on_startup_changed=on_startup_changed)
    window._startup_var = _FakeVar(not config.run_at_startup)
    window._startup_error = _FakeWidget()
    window._startup_check = _FakeWidget()
    return window


def test_window_startup_toggle_notifies_the_tray(config, monkeypatch):
    calls: list[bool] = []
    monkeypatch.setattr(
        status_window.startup,
        "set_run_at_startup",
        lambda cfg, enabled: setattr(cfg, "run_at_startup", enabled),
    )
    window = _window_with_fake_checkbox(config, lambda: calls.append(True))
    window._toggle_startup()
    assert calls == [True]


def test_failed_startup_toggle_does_not_notify_the_tray(config, monkeypatch):
    calls: list[bool] = []

    def locked_run_key(cfg, enabled) -> None:
        raise OSError("access denied")

    monkeypatch.setattr(status_window.startup, "set_run_at_startup", locked_run_key)
    window = _window_with_fake_checkbox(config, lambda: calls.append(True))
    wanted = window._startup_var.get()
    window._toggle_startup()
    assert calls == []
    assert window._startup_var.get() is not wanted


def test_unavailable_hotkey_message_names_the_hotkey():
    message, hint = problem_for_unavailable_hotkey("Ctrl+Alt+Q")
    assert "Ctrl+Alt+Q" in message
    assert "Ctrl+Alt+Q" in hint
