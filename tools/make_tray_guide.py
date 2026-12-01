"""Generate ``assets/tray-guide.png``, the "where is it?" picture in the status window.

Draws a stylised Windows 11 taskbar corner: the hidden-icons arrow, the
overflow flyout holding the Keyboard Wizard icon, and its right-click menu,
with numbered steps. Drawn instead of screenshotted so it shows no personal
desktop and can be regenerated after a menu change.

Usage: .venv/Scripts/python.exe tools/make_tray_guide.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
# Make the project root importable when run as a script.
sys.path.insert(0, str(REPO_ROOT))

from kbwizard import APP_DISPLAY_NAME  # noqa: E402

ICON = REPO_ROOT / "assets" / "icon.ico"
OUTPUT = REPO_ROOT / "assets" / "tray-guide.png"

WIDTH, HEIGHT = 640, 300
#: Drawn at this multiple, then downscaled, for smooth shapes and text.
SCALE = 3

BACKGROUND = (243, 245, 249)
TASKBAR = (32, 32, 32)
FLYOUT = (44, 44, 44)
SLOT = (78, 78, 78)
TASKBAR_GLYPH = (230, 230, 230)
MENU = (250, 250, 250)
MENU_BORDER = (200, 204, 210)
MENU_TEXT = (30, 30, 30)
MENU_HINT = (120, 120, 120)
ACCENT = (255, 170, 0)
TEXT = (28, 36, 52)

#: Mirrors the tray menu in kbwizard/app/tray.py; (label, checked, bold).
MENU_ITEMS: tuple[tuple[str, bool, bool] | None, ...] = (
    (f"Open {APP_DISPLAY_NAME}", False, True),
    None,
    ("Ready.", False, False),
    ("Hotkey: Ctrl+Alt+W", False, False),
    None,
    ("Run at startup", True, False),
    ("Switch keyboard language after convert", True, False),
    None,
    ("About", False, False),
    ("Quit", False, False),
)

STEPS = (
    "Click  ^  next to the clock",
    "Find the KW icon. Left-click\nopens this window",
    "Right-click it for settings\nor to quit",
)


def _s(value: float) -> int:
    return round(value * SCALE)


def _box(x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
    return (_s(x0), _s(y0), _s(x1), _s(y1))


def _font(px: float, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = ("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, _s(px))
        except OSError:
            continue
    return ImageFont.load_default()


def _badge(draw: ImageDraw.ImageDraw, cx: float, cy: float, number: int) -> None:
    r = 11
    draw.ellipse(_box(cx - r, cy - r, cx + r, cy + r), fill=ACCENT)
    draw.text((_s(cx), _s(cy)), str(number), font=_font(13, bold=True), fill=TEXT, anchor="mm")


def _draw_taskbar(draw: ImageDraw.ImageDraw, chevron_x: float) -> None:
    top = HEIGHT - 46
    draw.rectangle(_box(0, top, WIDTH, HEIGHT), fill=TASKBAR)
    mid = top + 23
    # Pinned-app placeholders on the left, so the strip reads as a taskbar.
    for i in range(5):
        x = 24 + i * 40
        draw.rounded_rectangle(_box(x, mid - 12, x + 24, mid + 12), radius=_s(5), fill=SLOT)
    # Hidden-icons arrow.
    draw.rounded_rectangle(
        _box(chevron_x - 16, mid - 16, chevron_x + 16, mid + 16), radius=_s(5), fill=(64, 64, 64)
    )
    draw.line(
        [(_s(chevron_x - 6), _s(mid + 3)), (_s(chevron_x), _s(mid - 3)), (_s(chevron_x + 6), _s(mid + 3))],
        fill=TASKBAR_GLYPH,
        width=_s(2),
        joint="curve",
    )
    # Wi-Fi and speaker stand-ins, then the clock.
    wifi_x = chevron_x + 42
    for r in (10, 6):
        draw.arc(_box(wifi_x - r, mid - r + 4, wifi_x + r, mid + r + 4), 225, 315, fill=TASKBAR_GLYPH, width=_s(2))
    draw.ellipse(_box(wifi_x - 2, mid + 2, wifi_x + 2, mid + 6), fill=TASKBAR_GLYPH)
    spk_x = chevron_x + 70
    draw.polygon(
        [(_s(spk_x - 6), _s(mid - 3)), (_s(spk_x - 2), _s(mid - 3)), (_s(spk_x + 4), _s(mid - 8)),
         (_s(spk_x + 4), _s(mid + 8)), (_s(spk_x - 2), _s(mid + 3)), (_s(spk_x - 6), _s(mid + 3))],
        fill=TASKBAR_GLYPH,
    )
    clock_x = chevron_x + 128
    draw.text((_s(clock_x), _s(mid - 8)), "12:30", font=_font(12), fill=TASKBAR_GLYPH, anchor="mm")
    draw.text((_s(clock_x), _s(mid + 9)), "01/12/2026", font=_font(11), fill=TASKBAR_GLYPH, anchor="mm")


def _draw_flyout(image: Image.Image, draw: ImageDraw.ImageDraw, chevron_x: float) -> tuple[float, float]:
    """Draw the overflow flyout above the arrow; return the centre of the KW icon."""
    cell, gap, pad = 30, 10, 12
    width = 3 * cell + 2 * gap + 2 * pad
    height = 2 * cell + gap + 2 * pad
    x0 = chevron_x - width / 2
    y1 = HEIGHT - 46 - 8
    y0 = y1 - height
    draw.rounded_rectangle(_box(x0, y0, x0 + width, y1), radius=_s(8), fill=FLYOUT)

    icon = Image.open(ICON)
    icon.size = (32, 32)  # pick the 32 px frame from the .ico
    icon = icon.convert("RGBA").resize((_s(cell - 4), _s(cell - 4)), Image.LANCZOS)

    kw_slot = (1, 1)
    kw_centre = (0.0, 0.0)
    for row in range(2):
        for col in range(3):
            cx = x0 + pad + col * (cell + gap) + cell / 2
            cy = y0 + pad + row * (cell + gap) + cell / 2
            if (col, row) == kw_slot:
                kw_centre = (cx, cy)
                image.alpha_composite(icon, (_s(cx - (cell - 4) / 2), _s(cy - (cell - 4) / 2)))
                r = cell / 2 + 4
                draw.rounded_rectangle(_box(cx - r, cy - r, cx + r, cy + r), radius=_s(7), outline=ACCENT, width=_s(3))
            else:
                draw.rounded_rectangle(_box(cx - 10, cy - 10, cx + 10, cy + 10), radius=_s(4), fill=SLOT)
    return kw_centre


def _draw_menu(draw: ImageDraw.ImageDraw, x0: float, y0: float) -> tuple[float, float, float]:
    """Draw the tray's right-click menu; return its left edge, top and bottom."""
    width, row, sep = 240, 21, 9
    height = 8 + sum(sep if item is None else row for item in MENU_ITEMS) + 8
    draw.rounded_rectangle(_box(x0, y0, x0 + width, y0 + height), radius=_s(6), fill=MENU, outline=MENU_BORDER, width=_s(1))
    y = y0 + 8
    for item in MENU_ITEMS:
        if item is None:
            draw.line([(_s(x0 + 8), _s(y + sep / 2)), (_s(x0 + width - 8), _s(y + sep / 2))], fill=MENU_BORDER, width=_s(1))
            y += sep
            continue
        label, checked, bold = item
        colour = MENU_HINT if label.startswith(("Ready", "Hotkey")) else MENU_TEXT
        if checked:
            # Drawn, since Segoe UI has no check mark glyph.
            cy = y + row / 2
            draw.line(
                [(_s(x0 + 10), _s(cy)), (_s(x0 + 13), _s(cy + 3)), (_s(x0 + 19), _s(cy - 4))],
                fill=MENU_TEXT, width=_s(1.5), joint="curve",
            )
        draw.text((_s(x0 + 26), _s(y + row / 2)), label, font=_font(11, bold=bold), fill=colour, anchor="lm")
        y += row
    return x0, y0, y0 + height


def _draw_steps(draw: ImageDraw.ImageDraw) -> None:
    y = 34
    for number, text in enumerate(STEPS, start=1):
        _badge(draw, 32, y + 9, number)
        draw.multiline_text((_s(52), _s(y)), text, font=_font(13), fill=TEXT, spacing=_s(3))
        y += 58


def main() -> None:
    image = Image.new("RGBA", (_s(WIDTH), _s(HEIGHT)), BACKGROUND + (255,))
    draw = ImageDraw.Draw(image)
    chevron_x = 312

    _draw_taskbar(draw, chevron_x)
    kw_x, kw_y = _draw_flyout(image, draw, chevron_x)
    menu_x, menu_top, menu_bottom = _draw_menu(draw, WIDTH - 246, 14)
    # Connector from the highlighted icon to its menu.
    draw.line([(_s(kw_x + 20), _s(kw_y)), (_s(menu_x), _s(kw_y))], fill=ACCENT, width=_s(2))
    _draw_steps(draw)

    _badge(draw, chevron_x - 26, HEIGHT - 23, 1)
    _badge(draw, kw_x + 19, kw_y - 19, 2)
    _badge(draw, menu_x + 226, menu_top + 4, 3)

    image.resize((WIDTH, HEIGHT), Image.LANCZOS).convert("RGB").save(OUTPUT, optimize=True)
    print(f"Wrote {OUTPUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
