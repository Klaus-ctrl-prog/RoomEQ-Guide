"""Exercise in a fresh process with an empty user home and the real offline lock."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Profile(unittest.TestCase):
    def test_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder).resolve()
            target = profile / "Ziel"
            target.mkdir()
            local = profile / "Local"
            local.mkdir()
            env = dict(os.environ, USERPROFILE=str(profile), HOME=str(profile),
                       APPDATA=str(profile / "Roaming"), LOCALAPPDATA=str(local))
            code = """
import sys, tkinter as tk
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import planprobe, planwahl, pausenstand
base = Path(sys.argv[1])
assert planwahl.merkpfad().parent == pausenstand.SPERRE.parent == base.parent/"Local"/"RoomEQ-Guide"
w = tk.Tk()
w.withdraw()
f = planprobe.Fenster(w)
f.ordnerwahl = lambda title: str(base)
f.auswahl.wechsel("Stereo")
f.auswahl.sichern()
first = f.a.ordner
f.weiter(False, bestaetigt=True)
f.pause()
assert first.parent == pausenstand.appdir() / "Uebungen"
f.weiterknopf.invoke()
assert f.a.anzahl == 1
f.stopp_klick()
w.destroy()
"""
            subprocess.run([sys.executable, "-I", "-B", "-c", code, str(target)],
                           env=env, cwd=Path(__file__).resolve().parents[1], check=True, timeout=45)
            self.assertEqual(set(profile.iterdir()), {target, local})
            self.assertEqual(set(local.iterdir()), {local / "RoomEQ-Guide"})
            self.assertEqual({p.name for p in (local / "RoomEQ-Guide").iterdir()},
                             {"RoomEQ-Guide.lock", "Auswahl.json", "Uebungen"})
