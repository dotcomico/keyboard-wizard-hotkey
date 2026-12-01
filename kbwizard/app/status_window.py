"""The app's window: whether it is running, how to use it, and where to find it in the tray.

Tk must run on the main thread: on Windows its loop aborts the process
(``Tcl_AsyncDelete``) when driven from any other thread. The tray therefore
runs detached, and every call from another thread goes through a queue that
the Tk loop drains, so no Tk object is touched off the main thread.
"""

from __future__ import annotations

import io
import logging
import queue
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from PIL import Image

from kbwizard import APP_DISPLAY_NAME, __version__
from kbwizard.app import startup
from kbwizard.app.config import Config
from kbwizard.app.resources import DEMO_GIF_PATH, ICON_PATH, LOGO_PATH, TRAY_GUIDE_PATH

logger = logging.getLogger(__name__)

#: How often the Tk loop checks the command queue.
_POLL_MS = 100
_MIN_FRAME_MS = 20

_FONT = "Segoe UI"
_BG = "#ffffff"
_TEXT = "#1c2434"
_MUTED = "#5f6b7d"
_OK_BG, _OK_DOT = "#e9f7ee", "#1f9d55"
_WAIT_BG, _WAIT_DOT = "#f1f3f6", "#9aa3af"
_BAD_BG, _BAD_DOT = "#fdecec", "#d64545"

#: Display widths at 100 % scaling; images are resized for the monitor's DPI.
_CONTENT_WIDTH = 540
_LOGO_SIZE = 44


class StatusWindow:
    """Shows the service state, a short how-to with a demo, and a tray guide.

    ``run()`` blocks the main thread until ``request_quit()``. ``show``,
    ``set_running``, ``set_problem`` and ``request_quit`` are safe from any
    thread. Closing the window only hides it; the app keeps running.
    """

    def __init__(
        self,
        config: Config,
        hotkey_label: str,
        on_startup_changed: Callable[[], None] | None = None,
    ) -> None:
        #: Shared with the tray, so both show the same Run at startup state.
        self._config = config
        self._hotkey_label = hotkey_label
        #: Lets the tray redraw its Run at startup tick, which it caches.
        self._on_startup_changed = on_startup_changed or (lambda: None)
        self._commands: queue.Queue[tuple[str, tuple]] = queue.Queue()
        self._root: tk.Tk | None = None
        self._scale = 1.0
        self._images: list[tk.PhotoImage] = []
        self._gif: Image.Image | None = None
        self._gif_frame = 0
        self._gif_photo: tk.PhotoImage | None = None
        self._gif_job: str | None = None
        self._showing_help = False
        self._placed = False

    def show(self) -> None:
        """Open the window, or bring it to the front if it is already open."""
        self._commands.put(("show", ()))

    def set_running(self) -> None:
        """Report that the hotkey is registered and conversions will work."""
        self._commands.put(("state", ("running", "", "")))

    def set_problem(self, message: str, hint: str) -> None:
        """Report that the app is running but the hotkey does not work."""
        self._commands.put(("state", ("problem", message, hint)))

    def request_quit(self) -> None:
        """End ``run()``; safe to call before it starts."""
        self._commands.put(("quit", ()))

    def run(self) -> None:
        """Run the Tk loop on the calling (main) thread until ``request_quit()``.

        If Tk cannot start, the window is unavailable but the app keeps
        running in the tray, so this still blocks until quit.
        """
        try:
            self._root = tk.Tk()
        except tk.TclError:
            logger.exception("Could not start the window; continuing in the tray only")
            self._wait_for_quit_without_tk()
            return
        self._build()
        self._root.after(_POLL_MS, self._drain_commands)
        self._root.mainloop()
        self._root.destroy()
        self._root = None

    def _wait_for_quit_without_tk(self) -> None:
        while self._commands.get()[0] != "quit":
            pass

    def _drain_commands(self) -> None:
        root = self._root
        assert root is not None
        # Rescheduled first: if a command raises, polling must go on, or a
        # later Quit is never seen and the process lingers without its tray icon.
        root.after(_POLL_MS, self._drain_commands)
        while True:
            try:
                name, args = self._commands.get_nowait()
            except queue.Empty:
                break
            if name == "quit":
                root.quit()
                return
            if name == "show":
                self._present()
            elif name == "state":
                self._render_state(*args)
        # A tray toggle changes the shared config; keep the checkbox in step.
        if self._startup_var.get() != self._config.run_at_startup:
            self._startup_var.set(self._config.run_at_startup)

    def _px(self, value: float) -> int:
        return round(value * self._scale)

    def _photo(self, image: Image.Image, width: int) -> tk.PhotoImage:
        """Convert ``image`` to a Tk image ``width`` px wide at 100 % scaling, DPI-adjusted."""
        target_w = self._px(width)
        target_h = round(image.height * target_w / image.width)
        resized = image.convert("RGB").resize((target_w, target_h), Image.LANCZOS)
        # PPM needs no compression, so this stays fast enough to run per GIF frame.
        buffer = io.BytesIO()
        resized.save(buffer, format="PPM")
        return tk.PhotoImage(data=buffer.getvalue(), format="PPM")

    def _build(self) -> None:
        root = self._root
        assert root is not None
        # Tk reports the monitor's DPI once the process is DPI-aware.
        self._scale = max(1.0, root.winfo_fpixels("1i") / 96)
        root.withdraw()
        root.title(APP_DISPLAY_NAME)
        root.configure(bg=_BG)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self._hide)
        root.report_callback_exception = self._log_callback_exception
        if ICON_PATH.exists():
            root.iconbitmap(default=str(ICON_PATH))

        outer = tk.Frame(root, bg=_BG, padx=self._px(24), pady=self._px(18))
        outer.pack(fill="both", expand=True)
        self._build_header(outer)
        self._build_status(outer)
        # Both pages share one grid cell, so the window is sized for the
        # taller one and keeps its size when switching between them.
        pages = tk.Frame(outer, bg=_BG)
        pages.pack(fill="x")
        self._main_page = self._build_main_page(pages)
        self._help_page = self._build_help_page(pages)
        for page in (self._main_page, self._help_page):
            # Stretched to fill the cell, so the page on top fully covers the other.
            page.grid(row=0, column=0, sticky="nsew")
        # Stacking order follows creation order, not grid order.
        self._main_page.tkraise()
        self._build_footer(outer)
        self._render_state("starting", "", "")

    def _label(self, parent: tk.Misc, text: str, size: int = 10, bold: bool = False,
               color: str = _TEXT, **kwargs) -> tk.Label:
        weight = "bold" if bold else "normal"
        return tk.Label(parent, text=text, font=(_FONT, size, weight), fg=color,
                        bg=kwargs.pop("bg", _BG), justify="left", anchor="w", **kwargs)

    def _build_header(self, parent: tk.Frame) -> None:
        header = tk.Frame(parent, bg=_BG)
        header.pack(fill="x")
        if LOGO_PATH.exists():
            logo = self._photo(Image.open(LOGO_PATH), _LOGO_SIZE)
            self._images.append(logo)
            tk.Label(header, image=logo, bg=_BG).pack(side="left", padx=(0, self._px(12)))
        titles = tk.Frame(header, bg=_BG)
        titles.pack(side="left")
        self._label(titles, APP_DISPLAY_NAME, size=16, bold=True).pack(anchor="w")
        self._label(titles, f"Version {__version__}  ·  fixes text typed in the wrong language",
                    size=9, color=_MUTED).pack(anchor="w")
        self._help_button = tk.Button(
            header, text="?  Where is it?", command=self._toggle_help, font=(_FONT, 10),
            relief="flat", bg="#eef2f8", activebackground="#dde5f2", fg=_TEXT,
            padx=self._px(12), pady=self._px(4), cursor="hand2", bd=0,
        )
        self._help_button.pack(side="right")

    def _build_status(self, parent: tk.Frame) -> None:
        self._status_card = tk.Frame(parent, padx=self._px(14), pady=self._px(10))
        self._status_card.pack(fill="x", pady=(self._px(16), self._px(6)))
        dot_size = self._px(12)
        self._status_dot = tk.Canvas(self._status_card, width=dot_size, height=dot_size,
                                     highlightthickness=0, bd=0)
        self._status_dot.pack(side="left", anchor="n", pady=(self._px(5), 0))
        self._status_dot_oval = self._status_dot.create_oval(1, 1, dot_size - 1, dot_size - 1, width=0)
        texts = tk.Frame(self._status_card)
        texts.pack(side="left", fill="x", padx=(self._px(10), 0))
        self._status_texts = texts
        self._status_title = self._label(texts, "", size=11, bold=True)
        self._status_title.pack(anchor="w")
        self._status_hint = self._label(texts, "", size=10, color=_MUTED,
                                        wraplength=self._px(_CONTENT_WIDTH - 60))
        self._status_hint.pack(anchor="w")

        self._startup_var = tk.BooleanVar(value=self._config.run_at_startup)
        # ttk draws the native Windows check box, which scales with DPI.
        ttk.Style().configure("Window.TCheckbutton", background=_BG, foreground=_TEXT,
                              font=(_FONT, 10))
        self._startup_check = ttk.Checkbutton(
            parent, text="Start automatically when I sign in to Windows",
            variable=self._startup_var, command=self._toggle_startup,
            style="Window.TCheckbutton", cursor="hand2",
        )
        self._startup_check.pack(fill="x")
        # Packed only while there is an error to show.
        self._startup_error = self._label(parent, "", size=9, color=_BAD_DOT)

    def _build_main_page(self, parent: tk.Frame) -> tk.Frame:
        page = tk.Frame(parent, bg=_BG)
        self._label(page, "How it works", size=12, bold=True).pack(anchor="w", pady=(self._px(8), self._px(4)))
        steps = (
            # No trailing period: it would render on the wrong side of the Hebrew word.
            "Typed in the wrong language? For example akuo instead of שלום",
            "Select the text.",
            f"Press {self._hotkey_label}. The text is fixed in place, and the keyboard "
            "switches to the right language.",
        )
        for number, text in enumerate(steps, start=1):
            row = tk.Frame(page, bg=_BG)
            row.pack(fill="x", pady=self._px(1))
            self._label(row, f"{number}.", bold=True, width=2).pack(side="left", anchor="n")
            self._label(row, text, wraplength=self._px(_CONTENT_WIDTH - 30)).pack(side="left", fill="x")
        self._label(page, "Works both ways, in any app: Notepad, Word, browsers, chats.",
                    size=9, color=_MUTED).pack(anchor="w", pady=(self._px(2), self._px(8)))
        self._gif_label = tk.Label(page, bg=_BG, bd=1, relief="solid")
        if DEMO_GIF_PATH.exists():
            self._gif_label.pack(anchor="w")
        return page

    def _build_help_page(self, parent: tk.Frame) -> tk.Frame:
        page = tk.Frame(parent, bg=_BG)
        self._label(page, "Where is Keyboard Wizard?", size=12, bold=True).pack(
            anchor="w", pady=(self._px(8), self._px(4)))
        self._label(
            page,
            "It works quietly in the system tray, next to the clock. If you don't see the KW "
            "icon, click the ^ arrow. Left-click the icon to open this window; right-click it "
            "for Run at startup, the language switch, About and Quit.",
            wraplength=self._px(_CONTENT_WIDTH),
        ).pack(anchor="w", pady=(0, self._px(6)))
        if TRAY_GUIDE_PATH.exists():
            guide = self._photo(Image.open(TRAY_GUIDE_PATH), _CONTENT_WIDTH)
            self._images.append(guide)
            tk.Label(page, image=guide, bg=_BG, bd=1, relief="solid").pack(anchor="w", pady=(self._px(2), self._px(8)))
        self._label(
            page,
            "Not in the tray? It was closed with Quit. Open Keyboard Wizard again from where "
            "you saved it; if it is already running, this window appears instead.",
            size=9, color=_MUTED, wraplength=self._px(_CONTENT_WIDTH),
        ).pack(anchor="w")
        return page

    def _build_footer(self, parent: tk.Frame) -> None:
        footer = tk.Frame(parent, bg=_BG)
        footer.pack(fill="x", pady=(self._px(14), 0))
        self._label(footer, "Closing this window keeps Keyboard Wizard running in the tray.",
                    size=9, color=_MUTED).pack(side="left")
        tk.Button(
            footer, text="Close", command=self._hide, font=(_FONT, 10), width=10,
            relief="flat", bg="#2667d2", activebackground="#1f56b0", fg="white",
            activeforeground="white", cursor="hand2", bd=0, pady=self._px(4),
        ).pack(side="right")

    def _render_state(self, state: str, message: str, hint: str) -> None:
        if state == "running":
            bg, dot = _OK_BG, _OK_DOT
            title = "Keyboard Wizard is running"
            hint = f"Ready: select text and press {self._hotkey_label}."
        elif state == "problem":
            bg, dot, title = _BAD_BG, _BAD_DOT, f"Not working: {message}"
        else:
            bg, dot = _WAIT_BG, _WAIT_DOT
            title, hint = "Starting…", ""
        for widget in (self._status_card, self._status_dot, self._status_texts,
                       self._status_title, self._status_hint):
            widget.configure(bg=bg)
        self._status_dot.itemconfigure(self._status_dot_oval, fill=dot)
        self._status_title.configure(text=title)
        self._status_hint.configure(text=hint)

    def _toggle_startup(self) -> None:
        wanted = self._startup_var.get()
        try:
            startup.set_run_at_startup(self._config, wanted)
        except OSError:
            logger.exception("Failed to update the Windows startup registry entry")
            self._startup_var.set(not wanted)
            self._startup_error.configure(text="Could not change the startup setting.")
            self._startup_error.pack(fill="x", after=self._startup_check)
            return
        self._startup_error.pack_forget()
        self._on_startup_changed()

    def _toggle_help(self) -> None:
        self._showing_help = not self._showing_help
        if self._showing_help:
            self._help_page.tkraise()
            self._help_button.configure(text="←  Back")
            self._stop_gif()
        else:
            self._main_page.tkraise()
            self._help_button.configure(text="?  Where is it?")
            self._start_gif()

    def _present(self) -> None:
        root = self._root
        assert root is not None
        if not self._placed:
            self._center(root)
            self._placed = True
        root.deiconify()
        root.lift()
        # Briefly topmost: Windows otherwise may only flash the taskbar button.
        root.attributes("-topmost", True)
        root.after(300, lambda: root.attributes("-topmost", False))
        root.focus_force()
        if not self._showing_help:
            self._start_gif()

    @staticmethod
    def _center(root: tk.Tk) -> None:
        """Centre the window a little above the middle of the primary screen."""
        root.update_idletasks()
        width, height = root.winfo_reqwidth(), root.winfo_reqheight()
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 3)
        root.geometry(f"+{x}+{y}")

    def _hide(self) -> None:
        assert self._root is not None
        self._stop_gif()
        self._root.withdraw()

    def _start_gif(self) -> None:
        if self._gif_job is not None or not DEMO_GIF_PATH.exists():
            return
        if self._gif is None:
            try:
                self._gif = Image.open(DEMO_GIF_PATH)
            except OSError:
                logger.exception("Could not open the demo animation")
                return
        self._next_gif_frame()

    def _stop_gif(self) -> None:
        if self._gif_job is not None and self._root is not None:
            self._root.after_cancel(self._gif_job)
        self._gif_job = None

    def _next_gif_frame(self) -> None:
        """Show the next demo frame; frames are decoded on demand rather than preloaded."""
        gif = self._gif
        assert gif is not None and self._root is not None
        try:
            gif.seek(self._gif_frame)
        except EOFError:
            self._gif_frame = 0
            gif.seek(0)
        self._gif_photo = self._photo(gif, _CONTENT_WIDTH)
        self._gif_label.configure(image=self._gif_photo)
        delay = max(_MIN_FRAME_MS, int(gif.info.get("duration", 100)))
        self._gif_frame += 1
        self._gif_job = self._root.after(delay, self._next_gif_frame)

    def _log_callback_exception(self, exc_type, exc, tb) -> None:
        logger.error("Error in the window", exc_info=(exc_type, exc, tb))


def problem_for_unavailable_hotkey(hotkey_label: str) -> tuple[str, str]:
    """Return the window's message and hint for a hotkey another app has taken."""
    return (
        f"{hotkey_label} is used by another app.",
        f"Close the app that uses {hotkey_label}, then quit and reopen Keyboard Wizard.",
    )


#: Shown when starting the hotkey fails for an unexpected reason.
UNEXPECTED_PROBLEM: tuple[str, str] = (
    "the hotkey could not start.",
    "Quit and reopen Keyboard Wizard. If it keeps happening, the log in "
    "%APPDATA%\\KeyboardWizard\\kbwizard.log has the details.",
)
