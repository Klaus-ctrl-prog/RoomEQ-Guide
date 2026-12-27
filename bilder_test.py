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
    win.deiconify()
    win.update_idletasks()
    win.update()
    picture = ImageGrab.grab(window=int(win.wm_frame(), 0))
    assert picture.getcolors(35) is None
    with (output / f"{code}-{screen}.png").open("xb") as dest:
        picture.save(dest, format="PNG")


if __name__ == "__main__":
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for language in ("de", "en"):
            exercise(Path(tmp).resolve(), language, shot)
