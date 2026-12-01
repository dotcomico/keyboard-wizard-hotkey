"""Unit tests for the first-launch Run-at-startup default."""

from __future__ import annotations

import sys

import pytest

from kbwizard import main
from kbwizard.app.config import Config


@pytest.fixture
def config(tmp_path, monkeypatch):
    path = tmp_path / "KeyboardWizard" / "config.json"
    monkeypatch.setattr(Config, "config_path", staticmethod(lambda: path))
    return Config.load()


@pytest.fixture
def enable_calls(monkeypatch):
    calls: list[bool] = []
    monkeypatch.setattr(main.startup, "enable", lambda: calls.append(True))
    return calls


@pytest.fixture
def frozen(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)


def test_first_exe_launch_enables_startup(config, enable_calls, frozen):
    main._enable_startup_on_first_run(config)
    assert enable_calls == [True]
    assert Config.load().startup_default_applied is True


def test_default_applied_only_once(config, enable_calls, frozen):
    main._enable_startup_on_first_run(config)
    main._enable_startup_on_first_run(Config.load())
    assert enable_calls == [True]


def test_source_run_never_registers(config, enable_calls, monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    main._enable_startup_on_first_run(config)
    assert enable_calls == []
    assert config.startup_default_applied is False


def test_registry_error_is_logged_not_raised(config, frozen, monkeypatch):
    def fail() -> None:
        raise OSError("policy-locked Run key")

    monkeypatch.setattr(main.startup, "enable", fail)
    main._enable_startup_on_first_run(config)
    assert config.startup_default_applied is True


def test_second_launch_asks_the_running_instance_to_show(monkeypatch):
    requests: list[bool] = []
    monkeypatch.setattr(main.show_request, "request_show", lambda: requests.append(True) or True)
    main._hand_off_to_running_instance(silent=False)
    assert requests == [True]


def test_second_launch_at_sign_in_stays_silent(monkeypatch):
    requests: list[bool] = []
    monkeypatch.setattr(main.show_request, "request_show", lambda: requests.append(True) or True)
    main._hand_off_to_running_instance(silent=True)
    assert requests == []


def test_source_run_never_rewrites_the_startup_entry(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(main.startup, "refresh", lambda: pytest.fail("refresh called"))
    main._refresh_startup_command()


def test_startup_refresh_error_is_logged_not_raised(frozen, monkeypatch):
    def fail() -> bool:
        raise OSError("policy-locked Run key")

    monkeypatch.setattr(main.startup, "refresh", fail)
    main._refresh_startup_command()
