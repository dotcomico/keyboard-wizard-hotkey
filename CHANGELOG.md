# Changelog

All notable changes to Keyboard Wizard are listed here. Versions follow [Semantic Versioning](https://semver.org/); each one has a matching [GitHub release](https://github.com/dotcomico/keyboard-wizard-hotkey/releases) with the exe.

## [1.1.0] - 2026-12-01

### Added
- A Keyboard Wizard window that confirms the app is running, shows the active hotkey and a short demo, and has a **? Where is it?** page showing where the tray icon lives. It opens when you run the exe, and from a left-click on the tray icon or **Open Keyboard Wizard** in the tray menu. Closing it keeps the app running in the tray.
- A **Start automatically when I sign in to Windows** checkbox in the window, kept in step with the tray's **Run at startup** item.
- The window shows when the hotkey can't be registered (for example, another app already uses it) and how to fix it.

### Changed
- Running the exe while Keyboard Wizard is already running now brings up the running copy's window instead of exiting with no visible effect.
- The startup entry now launches with `--startup`, so a sign-in start stays silent in the tray. An existing entry from 1.0.0 is updated automatically on the first launch of the new exe.

### Upgrading from 1.0.0
Choose **Quit** in the old version's tray menu, then run the new exe from a permanent folder.

## [1.0.0] - 2026-11-24

First public release.

- Select text typed in the wrong keyboard layout and press **Ctrl+Alt+W** to retype it by physical key position, Hebrew ⇄ English in both directions, then switch the input language to match.
- No keyboard hook: the hotkey uses the Win32 `RegisterHotKey` API. Selected text is never logged or stored, and the clipboard is restored after pasting.
- Tray icon with status, Run at startup (turned on at the exe's first launch) and an About entry with the license and third-party notices.
- Freeware, all rights reserved.

[1.1.0]: https://github.com/dotcomico/keyboard-wizard-hotkey/releases/tag/v1.1.0
[1.0.0]: https://github.com/dotcomico/keyboard-wizard-hotkey/releases/tag/v1.0.0
