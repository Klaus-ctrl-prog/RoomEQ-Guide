"""Exercise in a fresh process with an empty user home and the real offline lock."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import planprobe, planwahl, pausenstand
base = Path(sys.argv[1])
assert planwahl.merkpfad().parent == pausenstand.SPERRE.parent == base.parent/"Local"/"RoomEQ-Guide"
import prueffenster
w = prueffenster.neu()
assert w.state() == "withdrawn" and float(w.attributes("-alpha")) == 0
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
            guide = local / "RoomEQ-Guide"
            (lock,) = guide.glob("Probe-*.lock")
            self.assertRegex(lock.name, r"^Probe-[a-f0-9]{64}[.]lock$")
            self.assertEqual({p.name for p in guide.iterdir()},
                             {"RoomEQ-Guide.lock", "Auswahl.json", "Uebungen", lock.name, "Pruefungen"})
            logs = list((guide / "Pruefungen").iterdir())
            self.assertEqual(len(logs), 2)
            gruende = []
            for log in logs:
                self.assertRegex(log.name, r"^[a-f0-9]{32}[.]jsonl$")
                zeilen = [json.loads(line) for line in log.read_bytes().splitlines()]
                self.assertTrue(all(set(e) == {"zeit", "grund", "pruefungen", "schritt"} for e in zeilen))
                self.assertNotIn(str(profile), str(zeilen))
                gruende.append([e["grund"] for e in zeilen])
            self.assertCountEqual(gruende, [["start", "bereit", "gespeichert", "pause"],
                                           ["start", "bereit", "stopp"]])
