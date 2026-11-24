# Roadmap

Planned improvements, roughly in priority order. Nothing here is committed to a date. Every shipped change bumps the version in `kbwizard/__init__.py` and gets its own GitHub release; v1.0.0 is not rebuilt.

## 1. Detect the user's installed keyboard layouts

**Today:** conversion uses two built-in tables, Windows **US English** and Windows **Hebrew**, keyed by physical scan code. What is printed on the keycaps never matters; only the Windows layout does. Hebrew letters sit on the same keys in every common Hebrew layout, so words always convert correctly.

**Gap:** a user on a different Windows variant, such as **Hebrew (Standard)** or **English (UK)**, may get a few punctuation marks wrong (for example `"`, `;`, `/`). A non-QWERTY English layout (Dvorak, Colemak) would convert letters wrongly too.

**Plan:**
- At startup, read the English and Hebrew layouts the user actually has installed and build the conversion tables from them with `ToUnicodeEx`. `tools/dump_layout.py` already reads a layout this way; move that logic into a `win32/` adapter so the app can use it.
- Keep the built-in tables as the fallback when a layout can't be read, and keep `core/` pure: the adapter produces a table, `core/converter.py` only consumes it.
- No user setting: detection is automatic, so there is nothing to choose or get wrong.
- Tests: unit-test table building with a faked `ToUnicodeEx`; extend `tests/test_layout_os.py` to cover every installed Hebrew/English variant.

## 2. Icon refresh (optional)

**Today:** a blue keycap with "KW" (`tools/make_icon.py`). It reads well at tray size and stays the default.

**Option:** add a "wizard" touch while keeping the keycap, for example a gold sparkle, a star badge, or a small wizard hat. Variants have been drafted and reviewed outside the repo; no decision yet.

**If adopted:**
- Port the chosen drawing into `tools/make_icon.py` and re-run it, which regenerates `assets/icon.ico`, `assets/logo.png` and `assets/social-preview.png` together.
- Check the 16 px and 24 px sizes on both light and dark taskbars.
- Rebuild, release under a new version, and re-upload the social preview in the repository settings.

## 3. Animated logo for the README

A short looping GIF for the top of the README and for sharing: the keycap is pressed, sparkles burst from it, and a small wizard pops out, then it settles back to the static icon.

- Generate it from a script in `tools/` (Pillow frames built on the same keycap drawing as `make_icon.py`), so it stays consistent with the icon and can be regenerated.
- Keep it under about 1 MB and a few seconds long. The tray icon stays static; the animation is for the README and promotion only.
