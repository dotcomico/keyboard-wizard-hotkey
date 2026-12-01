"""Lets a second launch ask the running instance to show its window, via a named event.

A second launch can't run its own copy, so it signals the running one to
show its window rather than exit with no visible effect.
"""

from __future__ import annotations

import ctypes
import logging
import threading
from ctypes import wintypes
from typing import Callable

from kbwizard import APP_NAME

logger = logging.getLogger(__name__)

DEFAULT_EVENT_NAME = f"Local\\{APP_NAME}ShowWindow"

_EVENT_MODIFY_STATE = 0x0002
_INFINITE = 0xFFFFFFFF
_WAIT_OBJECT_0 = 0

_ASFW_ANY = -1

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
# Private instance: pystray sets argtypes on the shared ctypes.windll.user32.
_user32 = ctypes.WinDLL("user32", use_last_error=True)

_user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]
_user32.AllowSetForegroundWindow.restype = wintypes.BOOL

_kernel32.CreateEventW.argtypes = [
    ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR,
]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.OpenEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = [wintypes.HANDLE]
_kernel32.SetEvent.restype = wintypes.BOOL
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


def listen(on_request: Callable[[], None], name: str = DEFAULT_EVENT_NAME) -> None:
    """Call ``on_request`` on a daemon thread each time another process signals ``name``.

    The event handle is held by the thread for the life of the process.

    Raises:
        OSError: If the event cannot be created.
    """
    # Auto-reset, so each signal wakes the waiter exactly once.
    handle = _kernel32.CreateEventW(None, False, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())

    def _wait_loop() -> None:
        while _kernel32.WaitForSingleObject(handle, _INFINITE) == _WAIT_OBJECT_0:
            try:
                on_request()
            except Exception:
                # Never let one bad request stop later launches from being heard.
                logger.exception("Show-window request handler failed")

    threading.Thread(target=_wait_loop, name="show-request", daemon=True).start()


def request_show(name: str = DEFAULT_EVENT_NAME) -> bool:
    """Signal the running instance to show its window; False if none is listening."""
    handle = _kernel32.OpenEventW(_EVENT_MODIFY_STATE, False, name)
    if not handle:
        return False
    # The user just launched this process, so it may take the foreground;
    # pass that right on, or the running instance's window opens behind
    # the active app.
    _user32.AllowSetForegroundWindow(ctypes.c_ulong(_ASFW_ANY).value)
    try:
        return bool(_kernel32.SetEvent(handle))
    finally:
        _kernel32.CloseHandle(handle)
