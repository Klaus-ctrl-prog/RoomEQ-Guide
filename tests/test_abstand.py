"""Freiwillige Ortsprüfung ohne Geräte, Plankopie oder Sitzung."""
import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_messkern import plan

import abstand
import pausenstand
import planprobe
import prueffenster


class AbstandTest(unittest.TestCase):
    def test_einheit_und_abstand(self):
        s = abstand.hinweis(["P01", "P02"], "P02 0.6 0,8 1,2\nP01 0 0 1.2")
        self.assertIn("171,5 Hz", s)
        self.assertIn("bleibt", s)
        self.assertIn("343 Hz", abstand.hinweis(["A", "B"], "A 0 0 0\nB 0 0 0,5"))

    def test_fehlende_und_identische_orte(self):
        self.assertIn("zwei Orte", abstand.hinweis(["A"], "A 0 0 0"))
        self.assertIn("identisch", abstand.hinweis(["A", "B"], "A 0 0 0\nB 0 0 0"))
        for text in ("", "A 0 1 1", "X 0 0 2", "A 0 0 1\nA 1 0 1", "A 0 0 0\nB nan 0 1",
                     "A 0 0 0\nB 0 inf 0", "A 1e308 0 0\nB -1e308 0 0", "A 0 x 0", "A 0 1"):
            with self.subTest(text=text):
                self.assertNotIn("Hz", abstand.hinweis(["A", "B"], text))

    def test_getrennte_gruppen(self):
        p = plan()
        s = p["schritte"][0]
        p["schritte"].extend([dict(s), dict(s, position="P03"), dict(s, block="B2"),
                              dict(s, position="P05", art="optional"),
                              dict(s, position="P06", art="bedingt"),
                              dict(s, position="P07", kanal=None, frage="Offen")])
        self.assertEqual(abstand.gruppen(p), {("B1", "L"): ["P01", "P03"], ("B1", "R"): ["P01"],
                                              ("B2", "L"): ["P01"]})

    def test_fenster(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        datei = tmp / "Test.json"
        p = plan()
        p["schritte"].append(dict(p["schritte"][0], position="P02", nr=3,
                                  id="B1.P02_L", messname="P02_L"))
        raw = json.dumps(p).encode()
        datei.write_bytes(raw)
        root = prueffenster.neu()
        self.addCleanup(root.destroy)
        f = planprobe.Fenster(root, str(datei), "0" * 64)
        f.abstand()
        self.assertIn("Nicht prüfbar", f.info.get())
        f.soll.set(pausenstand.summe(raw))
        f.abstand()
        dialog, = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel)]
        box, = dialog.winfo_children()
        def element(typ):
            return next(w for w in box.winfo_children() if isinstance(w, typ))
        self.assertEqual(dialog.state(), "withdrawn")
        eingabe = element(tk.Text)
        self.assertIn("P02", eingabe.get("1.0", "end"))
        eingabe.insert("1.end", "0 0 0")
        eingabe.insert("2.end", "1 0 0")
        root.update()
        element(ttk.Button).invoke()
        label = next(w for w in box.winfo_children() if isinstance(w, ttk.Label) and w.cget("textvariable"))
        self.assertIn("171,5 Hz", label.cget("text"))
        eingabe.insert("2.end", "3")
        root.update()
        self.assertNotIn("Hz", label.cget("text"))
        combo = element(ttk.Combobox)
        combo.current(1)
        combo.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertNotIn("P02", eingabe.get("1.0", "end"))
        dialog.destroy()
        self.assertIsNone(f.a)
        self.assertEqual(list(tmp.iterdir()), [datei])
        self.assertEqual(datei.read_bytes(), raw)
