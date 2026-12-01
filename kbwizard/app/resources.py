"""Paths of the files bundled with the app (icon, images, license texts)."""

from __future__ import annotations

import sys
from pathlib import Path


def resource_dir() -> Path:
    """Return the directory that holds ``assets/``, ``LICENSE`` and ``THIRD_PARTY_NOTICES.txt``.

    A PyInstaller one-file build extracts bundled data under ``sys._MEIPASS``.
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    # kbwizard/app/resources.py -> project root
    return Path(__file__).resolve().parents[2]


ICON_PATH = resource_dir() / "assets" / "icon.ico"
LOGO_PATH = resource_dir() / "assets" / "logo.png"
TRAY_GUIDE_PATH = resource_dir() / "assets" / "tray-guide.png"
DEMO_GIF_PATH = resource_dir() / "docs" / "demo.gif"
LICENSE_PATH = resource_dir() / "LICENSE"
NOTICES_PATH = resource_dir() / "THIRD_PARTY_NOTICES.txt"
