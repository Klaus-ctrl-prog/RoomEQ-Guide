"""Exercise the normal route across processes. Only temporary homes are used."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import automatik as au
import pausenstand as ps
import planprobe
import prueffenster
import texte


class Practice(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "Kleine Übung"
        self.tmp.mkdir()
        self.enterContext(patch.dict(os.environ, {"LOCALAPPDATA": str(self.tmp)}))
        self.enterContext(patch.object(ps, "SPERRE", ps.appdir() / "RoomEQ-Guide.lock"))
        self.enterContext(patch.object(texte, "sprache", "de"))
        self.dialog = self.enterContext(patch.object(planprobe.filedialog, "askdirectory",
                                                     side_effect=AssertionError("dialog")))
        self.errors = []

    def tearDown(self):
        self.dialog.assert_not_called()
        self.assertEqual(self.errors, [])
        self.assertFalse(list(self.tmp.rglob("*.wav")))

    def window(self):
        root = prueffenster.neu()
        prueffenster.fehler(root, lambda t, v, tb: self.errors.append(v))
        self.addCleanup(root.destroy)
        return planprobe.Fenster(root)

    def start(self):
        f = self.window()
        f.auswahl.anzeigen()
        f.auswahl.sichern()
        self.assertTrue(f.a, f.info.get())
        return f

    def test_process(self):
        f = self.window()
        f.auswahl.wechsel("Stereo mit Subwoofer")
        f.auswahl.e.update(plaetze=["P01", "P02"], hauptplatz="P02")
        f.sprache("en")
        f.auswahl.sichern()
        f.weiter(False, bestaetigt=True)
        f.pause()
        self.assertEqual(f.weiterknopf.cget("text"), "Continue at step 2 of 6")
        script = """
import sys
from unittest.mock import patch
sys.path.insert(0, ".")
import automatik, planprobe, texte
texte.sprache = automatik.sprache()
assert texte.sprache == "en"
import prueffenster
w = prueffenster.neu()
assert w.state() == "withdrawn" and float(w.attributes("-alpha")) == 0
with patch.object(planprobe.filedialog, "askdirectory", side_effect=AssertionError):
    f = planprobe.Fenster(w)
    assert f.auswahl.name == "Stereo mit Subwoofer"
    assert f.auswahl.e["plaetze"] == ["P01", "P02"]
    assert f.auswahl.e["hauptplatz"] == "P02"
    f.weiterknopf.invoke()
    assert f.a.anzahl == 1 and f.ort_offen
    assert f.a.probeweg == "Eingang 1 / Ausgang 1"
    f.weiter(False, bestaetigt=True)
    assert f.a.anzahl == 1
    f.ort_bestaetigen()
    f.weiter(False, bestaetigt=True)
    assert f.a.anzahl == 2
w.destroy()
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", script], cwd=BASE, check=True, timeout=45)
        f.weiterknopf.invoke()
        self.assertIsNone(f.a)
        self.assertIn("changed", f.info.get())
        self.assertEqual(f.funde[0][3]["nr"], 2)

    def test_two_open_and_complete(self):
        old = self.start().a.ordner
        os.utime(old / "Stand.json", (1000000000, 1000000000))
        f = self.window()
        f.auswahl.anzeigen()
        f.auswahl.e["plaetze"] = ["P01"]
        f.auswahl.sichern()
        new = f.a.ordner
        f.pause()
        self.assertEqual([item[1] for item in f.funde], [new, old])
        f.weiterknopf.invoke()
        self.assertEqual(f.a.ordner, new)
        f.ort_bestaetigen()
        for _ in range(2):
            f.weiter(False, bestaetigt=True)
        self.assertIsNone(f.a.aktuell)
        self.assertEqual([item[1] for item in au.offen()[0]], [old])
        self.assertEqual(au.offen()[1], [])

    def test_invalid(self):
        f = self.start()
        p = f.a.ordner
        f.pause()
        for file in (p/"Stand.json", p/"Stand-0000"/"Plan.json", p/"Stand-0000"/"Pause.json"):
            before = file.read_bytes()
            file.write_bytes(b"{")
            names = set(self.tmp.rglob("*"))
            f.beginn()
            self.assertFalse(f.funde)
            self.assertIn(p.name, f.info.get())
            self.assertEqual(set(self.tmp.rglob("*")), names)
            file.write_bytes(before)
        f.beginn()
        (p/"Stand.json").unlink()
        f.weiterknopf.invoke()
        self.assertIsNone(f.a)
        self.assertFalse(f.funde)
        self.assertEqual(list(au.basis().glob("Probe-*")), [p])

    def test_stop_before_final_directory_rename(self):
        f = self.start()
        a = f.a
        assert a is not None and a.aktuell is not None
        original = ps._marke

        def vor_veroeffentlichung(ziel, alt, offen=None, kontrollieren=None):
            original(ziel, alt, offen, kontrollieren)
            if offen:
                f.root.after(0, f.stopp_klick)

        with patch.object(ps, "_marke", vor_veroeffentlichung):
            f.bestaetigen(a, a.aktuell["id"])
        self.assertIsNone(f.a)
        self.assertIsNone(f.wecker)
        self.assertNotIn("Stand-0001", [p.name for p in a.ordner.iterdir()])
        self.assertEqual(ps.pruefen(a.ordner, kopie=False)[1]["nr"], 0)
        f.weiterknopf.invoke()
        assert f.a is not None and f.a.aktuell is not None
        self.assertEqual(f.a.anzahl, 0)
        f.ort_bestaetigen()
        f.bestaetigen(f.a, f.a.aktuell["id"])
        self.assertEqual(f.a.anzahl, 1)

    def test_duplicate_step_mouse_and_stale_callback(self):
        f = self.start()
        a = f.a
        assert a is not None and a.aktuell is not None
        schritt = a.aktuell["id"]
        button, = [b for row in f.seite.winfo_children() for b in row.winfo_children()
                   if isinstance(b, planprobe.tk.Button) and b.cget("text") == "Übungsschritt starten"]
        with patch.object(planprobe, "time") as clock:
            clock.monotonic.return_value = 100.0
            self.assertIsNone(f.mausklick(None))
            button.invoke()
            self.assertEqual(a.anzahl, 1, f.info.get())
            self.assertEqual(ps.pruefen(a.ordner, kopie=False)[1]["nr"], 1)
            self.assertEqual(f.mausklick(None), "break")
            f.bestaetigen(a, schritt)
        self.assertEqual(a.anzahl, 1)
        self.assertIsNone(f.check)
        self.assertEqual("Stille Übung · automatische Prüfung läuft", f.hinweis.cget("text"))

    def test_warten_stopp_kein_weiter(self):
        f = self.start()
        a = f.a
        assert a is not None and a.aktuell is not None
        marker = a.ordner / "Stand.json"
        saved = marker.read_bytes()
        marker.write_bytes(saved[:5])
        for erwartet in ("warten", "fehlt"):
            assert f.wecker is not None and f.kontrolle is not None
            f.root.after_cancel(f.wecker)
            f.beobachten()
            self.assertEqual(f.kontrolle.zustand, erwartet)
        marker.write_bytes(saved)
        f.bestaetigen(a, a.aktuell["id"])
        self.assertEqual(a.anzahl, 0)
        self.assertIsNone(f.wecker)
        self.assertIn("unvollständig", f.info.get())

    def test_two_windows(self):
        f = self.start()
        other = self.window()
        other.weiterknopf.invoke()
        assert other.kontrolle is not None
        self.assertEqual(other.kontrolle.zustand, "belegt")
        self.assertIsNone(other.wecker)
        other.ort_bestaetigen()
        f.weiter(False, bestaetigt=True)
        other.weiter(False, bestaetigt=True)
        self.assertIn("Nicht OK", other.info.get())
        self.assertEqual(ps.pruefen(f.a.ordner)[1]["nr"], 1)
        self.assertEqual(other.a.anzahl, 0)

    def test_no_redirect(self):
        self.assertRaises(ValueError, ps.lokal, self.tmp / ".." / "redirect")
        self.assertRaises(ValueError, ps.lokal, Path("relative"))
        if os.name == "nt":
            self.assertRaises(ValueError, ps.lokal, Path(r"\\invalid\share\test"))
        target = self.tmp / "untouched"
        target.write_bytes(b"en")
        ps.appdir().mkdir()
        link = ps.appdir() / "Sprache.json"
        try:
            os.link(target, link)
        except OSError:
            # A restricted account or a FAT volume cannot create hard links.
            # Simulate that filesystem property without requesting more rights.
            link.write_bytes(target.read_bytes())
            original = Path.lstat
            def status(p):
                if p == link:
                    from types import SimpleNamespace
                    return SimpleNamespace(st_mode=target.stat().st_mode, st_nlink=2)
                return original(p)
            with patch.object(Path, "lstat", status), self.assertRaises(ValueError):
                au.merken("Sprache.json", {"code": "de"})
        else:
            with self.assertRaises(ValueError):
                au.merken("Sprache.json", {"code": "de"})
        self.assertEqual(link.read_bytes(), b"en")
        self.assertEqual(target.read_bytes(), b"en")
        with patch.dict(os.environ, LOCALAPPDATA=str(self.tmp / ".." / "redirect")):
            f = self.window()
            self.assertIn("Uebungen", f.info.get())
            f.auswahl.sichern()
            self.assertIsNone(f.a)
            self.assertFalse((self.tmp.parent / "redirect").exists())

    def test_languages(self):
        if os.name == "nt":
            for value, result in ((0x407, "de"), (0x807, "de"), (0x409, "en"), (0x41e, "en")):
                with patch("ctypes.windll.kernel32.GetUserDefaultUILanguage", return_value=value):
                    self.assertEqual(au.sprache(), result)
        f = self.window()
        for lang in ["de", "en", "de"]:
            f.sprache(lang)
            self.assertEqual(au.sprache(), lang)
