"""Portable offline exercise. No desktop, network connection or real devices needed."""
import hashlib
import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_messkern import plan

import messkern
import pausenstand
import planprobe


class Planfenster(unittest.TestCase):
    def setUp(self):
        self.ziel = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(pausenstand, "SPERRE", self.ziel / "test.lock"))
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.datei = self.ziel / "Probe.json"
        self.datei.write_bytes(json.dumps(plan()).encode())
        self.soll = hashlib.sha256(self.datei.read_bytes()).hexdigest()
        self.f = planprobe.Fenster(self.root, str(self.datei), self.soll)
        self.dialog = self.enterContext(
            patch.object(planprobe.filedialog, "askdirectory", return_value=str(self.ziel))
        )

    def test_keine_unbestaetigte_uebernahme(self):
        self.f.start(True)
        a = self.f.a
        self.assertIn("Dynamic EQ entfällt", self.texte())
        self.f.weiter(False)
        self.assertIn("Nicht OK", self.f.info.get())
        self.assertEqual(a.anzahl, 0)
        self.f.check.invoke()
        self.f.weiter(False)
        self.assertEqual(a.anzahl, 1)
        self.assertFalse(self.f.geprueft.get())
        self.assertIsNone(a.urteil)
        self.f.weiter(False)
        self.assertEqual(a.anzahl, 1)
        self.f.check.invoke()
        self.f.weiter(False)
        self.assertIn("OK · B1 / P01", self.f.info.get())
        self.assertIn("Probe abgeschlossen", self.texte())
        self.assertFalse(list(self.ziel.rglob("*.wav")))

    def texte(self):
        return [x.cget("text") for x in self.f.seite.winfo_children() if isinstance(x, tk.Label)]

    def test_stopp_und_geraetewechsel(self):
        self.f.start(True)
        self.f.check.invoke()
        self.f.weiter(False)
        ziel = self.f.a.ordner
        self.f.stopp.invoke()
        self.assertIsNone(self.f.a)
        self.assertIn("Angehalten", self.f.info.get())
        self.dialog.return_value = str(ziel)
        self.f.ausgang.set("Ausgang 2")
        self.f.start(False)
        self.assertIsNone(self.f.a)
        self.assertIn("Anderer Probeweg", self.f.info.get())
        self.f.ausgang.set("Ausgang 1")
        self.f.start(False)
        self.assertEqual(self.f.a.aktuell["kanal"], "R")
        self.f.pause()
        self.f.start(False)
        self.assertEqual(self.f.a.anzahl, 1)
        self.assertFalse(self.f.geprueft.get())

    def test_planwechsel_und_abbruch(self):
        self.f.soll.set("")
        self.f.start(True)
        self.dialog.assert_not_called()
        self.f.soll.set(self.soll)
        self.dialog.return_value = ""
        self.f.start(True)
        self.assertIsNone(self.f.a)
        self.dialog.return_value = str(self.ziel)
        self.f.start(True)
        self.dialog.return_value = str(self.f.a.ordner)
        self.f.pause()
        self.datei.write_bytes(self.datei.read_bytes() + b" ")
        self.f.start(False)
        self.assertIn("Plan geändert", self.f.info.get())
        self.assertIsNone(self.f.a)

    def test_zweiter_erzeuger_gleiche_folge(self):
        erster = messkern.Sitzung(self.datei, self.soll, self.ziel / "A", neu=True)
        p = plan()
        p["quellen"][0]["datei"] = "andere-quelle"
        pfad = self.ziel / "B.json"
        pfad.write_bytes(json.dumps(p, indent=2, sort_keys=True).encode())
        sha = pausenstand.summe(pfad.read_bytes())
        zweiter = messkern.Sitzung(pfad, sha, self.ziel / "B", neu=True)
        for i in (1, 2):
            self.assertEqual(erster.aktuell, zweiter.aktuell)
            for a in (erster, zweiter):
                planprobe.uebernehmen(a, True, False)
                self.assertEqual(a.anzahl, i)
            erster = messkern.Sitzung(self.datei, self.soll, self.ziel / "A")
            zweiter = messkern.Sitzung(pfad, sha, self.ziel / "B")
        self.assertEqual(erster.urteil, zweiter.urteil)
        with self.assertRaisesRegex(RuntimeError, "Plan"):
            messkern.Sitzung(pfad, sha, self.ziel / "A")

    def test_smart_fehlender_aufbau_ist_ein_planfehler(self):
        p = plan()
        p.update(modul="smart453", fenster="geschlossen", heckklappe="geschlossen")
        p["schritte"] = [{
            "nr": 1, "id": "S001", "position": "M1", "kanal": "CH1", "block": "B0",
            "tuer": "geschlossen", "art": "pflicht", "rew_ausgang": None,
            "verdeck": "offen", "quelle_zeile": 1, "fenster": "geschlossen",
            "heckklappe": "geschlossen",
        }]
        for key in ("heckklappe", "fenster", "verdeck"):
            defekt = json.loads(json.dumps(p))
            del defekt["schritte"][0][key]
            self.datei.write_bytes(json.dumps(defekt).encode())
            self.f.soll.set(pausenstand.summe(self.datei.read_bytes()))
            with self.subTest(key=key):
                self.f.start(True)
                self.assertIsNone(self.f.a)
                self.assertIn("Nicht OK", self.f.info.get())
        self.assertFalse(list(self.ziel.glob("Probe-*")))

    def einzelplan(self, offen=()):
        import planersteller

        e = json.loads((Path(planersteller.__file__).parent / "planbeispiel.json").read_bytes())
        e.update(plaetze=["P01", "P02"], hauptplatz="P01")
        for k in offen:
            e["schaltung"][k] = None
        p = planersteller.entwurf(e)
        self.datei.write_bytes(pausenstand.kodieren(p))
        self.f.soll.set(pausenstand.summe(self.datei.read_bytes()))
        self.f.start(True)
        self.assertIsNotNone(self.f.a)
        return self.f.a

    def test_einzelantwort_bleibt_nach_pause_und_kontrolle_offen(self):
        a = self.einzelplan(("Sub",))
        for k in ("L", "R"):
            self.assertEqual(a.aktuell["kanal"], k)
            self.f.check.invoke()
            self.f.weiter(False)
        s = a.aktuell
        self.assertIn(s["frage"], self.texte())
        self.assertIsNone(self.f.check)
        for kanal in (None, "Sub", "Alle"):
            with self.assertRaises(RuntimeError):
                a.weiter(s["id"], kanal, s["tuer"])
        with self.assertRaises(RuntimeError):
            planprobe.uebernehmen(a, True, False)
        self.assertEqual(a.anzahl, 2)
        knoepfe = [b for p in self.f.seite.winfo_children() for b in p.winfo_children()
                   if hasattr(b, "invoke")]
        self.assertCountEqual([b.cget("text") for b in knoepfe], ["Offen lassen", "Pause"])
        next(b for b in knoepfe if b.cget("text") == "Offen lassen").invoke()
        self.assertEqual(a.anzahl, 3)
        self.f.pause()
        self.dialog.return_value = str(a.ordner)
        self.f.start(False)
        a = self.f.a
        self.assertEqual(a.aktuell["kanal"], "Alle")
        self.f.check.invoke()
        self.f.weiter(False)
        self.assertEqual(a.urteil, "Empfehlung")
        self.assertIn("Empfehlung", self.f.info.get())
        doc = json.loads((a.stand / "B1_manifest.json").read_bytes())
        self.assertTrue(doc["dry_run"])
        self.assertEqual([e["status"] for e in doc["entries"]],
                         ["completed", "completed", "open", "completed"])
        self.assertIsNone(doc["entries"][2]["channel"])
        self.assertIn(s["frage"], doc["entries"][2]["notes_text"])
        self.assertTrue(all(e["audio"] is None and e["rew_write"] is None for e in doc["entries"]))

    def test_offene_kontrolle_nicht_auf_andere_plaetze_uebertragen(self):
        a = self.einzelplan(("Alle",))
        with self.assertRaises(RuntimeError):
            planprobe.uebernehmen(a, False, True)
        for _ in range(3):
            planprobe.uebernehmen(a, True, False)
        self.assertIsNotNone(a.aktuell["frage"])
        planprobe.uebernehmen(a, False, True)
        self.assertEqual(a.urteil, "Empfehlung")
        for _ in range(3):
            planprobe.uebernehmen(a, True, False)
        self.assertIsNone(a.aktuell)
        self.assertEqual(a.urteil, "OK")

    def test_smart_offener_zweig_nur_auslassen(self):
        p = plan()
        p.update(modul="smart453", fenster="geschlossen", heckklappe="geschlossen")
        p["schritte"] = [{
            "nr": 1, "id": "S001", "position": "M1", "kanal": None, "block": "B0",
            "tuer": "geschlossen", "art": "optional", "rew_ausgang": None, "frage": "U",
            "verdeck": "offen", "quelle_zeile": 1, "fenster": "geschlossen",
            "heckklappe": "geschlossen",
        }]
        self.datei.write_bytes(json.dumps(p).encode())
        self.f.soll.set(pausenstand.summe(self.datei.read_bytes()))
        self.f.start(True)
        self.assertIn("Zuordnung offen. Nur Auslassen möglich.", self.texte())
        self.f.check.invoke()
        self.f.weiter(False)
        self.assertEqual(self.f.a.anzahl, 0)
        self.f.weiter(True)
        self.assertIn("Empfehlung", self.f.info.get())
