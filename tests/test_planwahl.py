"""Geführte RoomEQ Guide mit echten Tk-Knöpfen und ohne Geräte."""
import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_messkern import plan

import pausenstand as ps
import planprobe
import planwahl
import prueffenster


class AuswahlTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(ps, "SPERRE", self.tmp / "probe.lock"))
        self.enterContext(patch.dict("os.environ", {"LOCALAPPDATA": str(self.tmp)}))
        self.dialog = self.enterContext(
            patch.object(planprobe.filedialog, "askdirectory", return_value=str(self.tmp))
        )
        self.root = prueffenster.neu()
        self.addCleanup(self.root.destroy)
        self.errors = []
        prueffenster.fehler(self.root, lambda t, v, tb: self.errors.append(v))
        self.f = planprobe.Fenster(self.root)

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertFalse(list(self.tmp.rglob("*.wav")))

    def klick(self, text):
        knoepfe = [b for p in self.f.seite.winfo_children() for b in p.winfo_children()
                   if isinstance(b, (tk.Button, ttk.Button))]
        auswahl = [b for b in knoepfe if b.cget("text") == text]
        self.assertEqual(len(auswahl), 1, [b.cget("text") for b in knoepfe])
        auswahl[0].invoke()

    def antwort(self, wert):
        box, = [w for w in self.f.seite.winfo_children() if isinstance(w, ttk.Combobox)]
        box.current(box["values"].index(wert))
        self.klick("Übernehmen")

    def starten(self):
        self.klick("Passt, weiter")
        self.dialog.assert_not_called()
        self.assertIsNotNone(self.f.a, self.f.info.get())
        self.assertTrue(self.f.gefuehrt)

    def test_freiwilliger_abstand_bestaetigt_keinen_ort(self):
        self.starten()
        for _ in range(2):
            self.klick("Übungsschritt starten")
        a = self.f.a
        self.assertTrue(self.f.ort_offen)
        schritt = a.aktuell["id"]
        with patch("abstand.anzeigen") as anzeigen:
            self.klick("Abstand prüfen")
            anzeigen.assert_called_once_with(self.root, a.plan)
        self.assertTrue(self.f.ort_offen)
        self.assertEqual((a.anzahl, a.aktuell["id"]), (2, schritt))
        self.klick("Mikrofon steht")
        self.assertEqual(a.anzahl, 2)
        self.klick("Übungsschritt starten")
        self.assertEqual(a.anzahl, 3)

    def test_sieben_plaetze(self):
        self.starten()
        a = self.f.a
        self.assertFalse(a.plan["freigabe"])
        self.assertEqual(a.plan["verwendung"], "nur offline")
        klicks = []
        for i in range(14):
            s = a.aktuell
            self.assertEqual((s["position"], s["kanal"]), (f"P{i//2+1:02}", "LR"[i % 2]))
            self.assertIsNone(self.f.check)
            self.assertIs(self.f.ort_offen, i > 0 and i % 2 == 0)
            self.f.weiter(False)
            self.assertEqual(a.anzahl, i)
            if self.f.ort_offen:
                self.f.bestaetigen(a, s["id"])
                self.assertEqual(a.anzahl, i)
                self.klick("Mikrofon steht")
                klicks.append("Ort")
            self.klick("Übungsschritt starten")
            klicks.append(s["id"])
            self.f.bestaetigen(a, s["id"])
            self.assertEqual(a.anzahl, i + 1)
        self.assertIsNone(a.aktuell)
        self.assertEqual(len(klicks), 20)

    def test_eigener_plan_mit_frage(self):
        self.klick("Stereo mit Subwoofer")
        for knopf, wert in [("Plätze", "2"), ("Hauptplatz", "P02"), ("Tür", "offen"),
                             ("Ziel", "Einzelantworten mit Kontrolle"), ("Schaltung", "Sub")]:
            self.klick(knopf)
            self.antwort(wert)
        self.antwort("Nein oder unklar")
        self.starten()
        a = self.f.a
        self.assertEqual(planwahl.letzte(), "Stereo mit Subwoofer")
        self.assertEqual(a.plan["tuer"], "offen")
        self.assertEqual(len(a.plan["schritte"]), 7)
        self.assertEqual(a.plan["schritte"][-1]["id"], "B1.P02_Alle")
        for i in range(2):
            self.klick("Übungsschritt starten")
        self.assertTrue(a.aktuell["frage"])
        self.f.bestaetigen(a, a.aktuell["id"])
        self.assertEqual(a.anzahl, 2)
        self.klick("Offen lassen")
        self.assertEqual(a.urteil, "Empfehlung")
        self.assertTrue(self.f.ort_offen)
        self.f.stopp.invoke()
        self.assertIsNone(self.f.a)
        self.assertEqual(ps.pruefen(a.ordner)[1]["nr"], 3)

    def test_pause_und_falscher_weg(self):
        self.klick("Erweitert")
        self.klick("Eigener Ordner und Signalweg")
        self.klick("Neue Probe")
        self.klick("Übungsschritt starten")
        alt = self.f.a
        self.klick("Pause")
        self.dialog.return_value = str(alt.ordner)
        self.f.ausgang.set("Ausgang 2")
        self.klick("Fortsetzen")
        self.assertIsNone(self.f.a)
        self.f.ausgang.set("Ausgang 1")
        self.klick("Fortsetzen")
        self.assertTrue(self.f.ort_offen)
        self.klick("Mikrofon steht")
        self.f.bestaetigen(alt, alt.aktuell["id"])
        self.assertEqual(self.f.a.anzahl, 1)
        alt.datei.write_bytes(alt.datei.read_bytes() + b" ")
        self.klick("Übungsschritt starten")
        self.assertIn("Nicht OK", self.f.info.get())
        self.assertEqual(self.f.a.anzahl, 1)

    def test_externe_auswahl_und_hash(self):
        path = self.tmp / "extern.json"
        path.write_bytes(json.dumps(plan()).encode())
        self.assertEqual(planwahl.VORLAGEN, ("Stereo", "Stereo mit Subwoofer"))
        self.klick("Erweitert")
        self.klick("Vorhandener Plan oder Fortsetzung")
        with patch.object(planprobe.filedialog, "askopenfilename", return_value=str(path)):
            self.klick("Durchsuchen")
        self.assertEqual(self.f.plan.get(), str(path))
        self.assertEqual(self.f.soll.get(), "")
        self.assertFalse(any(w.winfo_class() in {"TEntry", "Entry", "TCheckbutton"}
                             for box in self.f.seite.winfo_children()
                             for w in (box, *box.winfo_children())))
        self.f.soll.set("0" * 64)
        self.klick("Neue Probe")
        self.assertIsNone(self.f.a)
        self.assertIn("Plan geändert", self.f.info.get())
        beleg = self.tmp / "Getrennt.sha256"
        beleg.write_text(ps.summe(path.read_bytes()) + "  extern.json", encoding="utf8")
        with patch.object(planprobe.filedialog, "askopenfilename", return_value=str(beleg)):
            self.klick("Prüfdatei wählen")
        self.klick("Neue Probe")
        self.assertEqual(self.f.a.plan["modul"], "wohnzimmer")
        self.assertFalse(planwahl.merkpfad().exists())

    def test_abbruch_und_merkhilfe(self):
        self.dialog.return_value = ""
        self.klick("Erweitert")
        self.klick("Eigener Ordner und Signalweg")
        self.assertIsNone(self.f.a)
        self.assertFalse(list(self.tmp.iterdir()))
        self.f.stopp.invoke()
        self.assertIn("Angehalten", self.f.info.get())
        planwahl.merken("Stereo mit Subwoofer")
        self.assertEqual(planwahl.letzte(), "Stereo mit Subwoofer")
        planwahl.merkpfad().write_bytes(b"fremd")
        self.assertEqual(planwahl.letzte(), "Stereo")
        with self.assertRaises(ValueError):
            planwahl.vorschlag("Fremd")
        with self.assertRaises(ValueError):
            planwahl.vorschlag("Stereo", 100)
