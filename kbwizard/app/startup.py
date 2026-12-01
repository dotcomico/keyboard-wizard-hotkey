"""Run-at-startup entry in the per-user Run registry key (no admin rights needed)."""

from __future__ import annotations

import sys
import winreg
from pathlib import Path

from kbwizard import APP_NAME
from kbwizard.app.config import Config

#: Marks a login launch, so the app starts silently in the tray instead of
#: opening its window.
STARTUP_ARG = "--startup"

_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE_NAME = APP_NAME

#: Resolved from this file, not sys.argv[0], which depends on how the app was launched.
_MAIN_SCRIPT = Path(__file__).resolve().parents[1] / "main.py"


def _console_free_interpreter() -> str:
    """Prefer ``pythonw.exe`` so a login launch doesn't open a console window."""
    candidate = Path(sys.executable).with_name("pythonw.exe")
    return str(candidate) if candidate.exists() else sys.executable


def _launch_cmd() -> str:
    """Return the command stored in the Run key.

    A frozen build's ``sys.executable`` is the app itself; in dev mode the
    interpreter needs the entry script. Both paths are quoted since they may
    contain spaces.
    """
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" {STARTUP_ARG}'
    return f'"{_console_free_interpreter()}" "{_MAIN_SCRIPT}" {STARTUP_ARG}'


def launched_at_startup() -> bool:
    """Return whether this process was started by the Run-key entry."""
    return STARTUP_ARG in sys.argv[1:]


def _registered_cmd() -> str | None:
    """Return the command stored in the startup entry, or None if there is none."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_KEY) as k:
            value, _ = winreg.QueryValueEx(k, _RUN_VALUE_NAME)
            return str(value)
    except (FileNotFoundError, OSError):
        return None


def is_enabled() -> bool:
    """Return whether the startup entry exists; any registry error reads as disabled."""
    return _registered_cmd() is not None


def refresh() -> bool:
    """Point an existing startup entry at this exe if it names another path or command.

    Moving the exe after Run at startup was turned on leaves an entry that
    silently launches nothing at the next sign-in. A missing entry is left
    alone, since removing it is how the user turns the feature off.

    Returns:
        Whether the entry was rewritten.

    Raises:
        OSError: If the registry write fails.
    """
    current = _registered_cmd()
    if current is None or current == _launch_cmd():
        return False
    enable()
    return True


def enable() -> None:
    """Create or update the startup entry."""
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, _REG_KEY, access=winreg.KEY_SET_VALUE
    ) as k:
        winreg.SetValueEx(k, _RUN_VALUE_NAME, 0, winreg.REG_SZ, _launch_cmd())


def disable() -> None:
    """Remove the startup entry; a missing entry is not an error."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _REG_KEY, access=winreg.KEY_SET_VALUE
        ) as k:
            winreg.DeleteValue(k, _RUN_VALUE_NAME)
    except (FileNotFoundError, OSError):
        pass


def set_run_at_startup(config: Config, enabled: bool) -> None:
    """Add or remove the startup entry and persist the choice in ``config``.

    Raises:
        OSError: If the registry write fails; ``config`` is left unchanged.
    """
    enable() if enabled else disable()
    config.run_at_startup = enabled
    config.save()
