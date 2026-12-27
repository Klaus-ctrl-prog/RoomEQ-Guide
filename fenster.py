"""Initial window placement. Never move the window after the initial layout."""
from __future__ import annotations

import sys


def work_area(win):
    width, height = win.winfo_screenwidth(), win.winfo_screenheight()
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0):
            # SPI_GETWORKAREA returns the primary monitor excluding the taskbar.
            return (rect.left, rect.top, min(rect.right - rect.left, width),
                    min(rect.bottom - rect.top, height))
    return 0, 0, width, height


def place(win, width, height, min_width, min_height):
    x, y, w, h = work_area(win)
    # Geometry uses client dimensions but the offset refers to the outer frame.
    scale = max(1.0, float(win.tk.call("tk", "scaling")) * 0.75)
    mw, mh = max(1, w - round(24 * scale)), max(1, h - round(62 * scale))
    win.minsize(min(min_width, mw), min(min_height, mh))
    win.geometry(f"{min(width, mw)}x{min(height, mh)}+{x}+{y}")


def hide_test_window(win):
    """Keep test windows withdrawn, including while Tk runs idle callbacks."""
    win.withdraw()
    win.attributes("-alpha", 0.0)
    if sys.platform == "win32":
        win.attributes("-disabled", True)
        win.attributes("-toolwindow", True)
    if win.state() != "withdrawn" or float(win.attributes("-alpha")) != 0.0:
        raise RuntimeError("Hidden test window required")
