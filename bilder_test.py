"""Optional release test. Pillow is only needed for capturing the program window."""
import sys
import tempfile
from pathlib import Path

from PIL import ImageGrab

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base / "tests"))
from test_sprache import exercise


def shot(win, code, screen):
    from fenster import hide_test_window

    if float(win.attributes("-alpha")) != 0:
        hide_test_window(win)
    scale = max(1, float(win.tk.call("tk", "scaling")) * .75)
    win.geometry(f"{int(760*scale)}x{int(540*scale)}+12000+12000")
    # Use the non-activating state change only for this optional window capture.
    if sys.platform != "win32" or not win.attributes("-disabled"):
        raise RuntimeError("Hidden Windows test window required")
    win.state("normal")
    win.update_idletasks()
    win.update()
    import ctypes

    user = ctypes.WinDLL("user32")
    user.GetActiveWindow.restype = ctypes.c_void_p
    handle = int(win.wm_frame(), 0)
    if not handle or user.GetActiveWindow() or float(win.attributes("-alpha")) != 0:
        raise RuntimeError("Inactive transparent window required")
    picture = ImageGrab.grab(window=handle)
    assert picture.getcolors(35) is None
    with (output / f"{code}-{screen}.png").open("xb") as dest:
        picture.save(dest, format="PNG")


if __name__ == "__main__":
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for language in ("de", "en"):
            exercise(Path(tmp).resolve(), language, shot)
