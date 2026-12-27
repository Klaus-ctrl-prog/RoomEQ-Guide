"""Stille Planung ohne Geräte und ohne den Leseweg der Messprogramme zu erweitern."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import messkern
import pausenstand as ps
import planersteller as pe


def beispiel():
    return json.loads((Path(pe.__file__).parent / "planbeispiel.json").read_bytes())


class Planung(unittest.TestCase):
    def test_einzelantworten_ohne_kontrolle(self):
        e = beispiel()
        e["ziel"] = "Einzelantworten"
        p = pe.entwurf(e)
        self.assertIs(p["freigabe"], False)
        self.assertEqual(p["verwendung"], "nur offline")
        self.assertEqual([s["id"] for s in p["schritte"]],
                         [f"B1.P0{i}_{k}" for i in (1, 2, 3) for k in ("L", "R", "Sub")])
        self.assertEqual([s["nr"] for s in p["schritte"]], list(range(1, 10)))
        self.assertTrue(all(s["grund"] and s["kanal"] and s["frage"] is None for s in p["schritte"]))
        self.assertEqual(p["quellen"][0]["sha256"], ps.summe(ps.kodieren(e)))

    def test_kontrolle_nur_am_hauptplatz_ohne_weiteren_ortswechsel(self):
        p = pe.entwurf(beispiel())
        self.assertEqual(len(p["schritte"]), 10)
        self.assertEqual(p["schritte"][6]["id"], "B1.P02_Alle")
        self.assertEqual(p["schritte"][6]["aktiv"], ["L", "R", "Sub"])
        self.assertIn("Hauptplatz", p["schritte"][6]["grund"])
        self.assertEqual([s["nr"] for s in p["schritte"]], list(range(1, 11)))

    def test_sub_ist_nicht_automatisch_die_summe(self):
        for wert in (False, None):
            e = beispiel()
            e["einzeln"]["Sub"] = wert
            p = pe.entwurf(e)
            self.assertEqual(len(p["schritte"]), 10)
            self.assertEqual([s["nr"] for s in p["schritte"] if s["kanal"] is None], [3, 6, 10])
            for s in p["schritte"]:
                if s["kanal"] is None:
                    self.assertIn("Sub", s["frage"])
                    self.assertIsNone(s["aktiv"])
                    self.assertEqual(s["art"], "pflicht")
            self.assertEqual(p["schritte"][6]["kanal"], "Alle")

    def test_mitspielender_sub_und_fehlender_summenweg_bleiben_offen(self):
        e = beispiel()
        e["schaltung"]["L"] = ["L", "Sub"]
        e["schaltung"]["Alle"] = None
        p = pe.entwurf(e)
        self.assertEqual([s["nr"] for s in p["schritte"] if s["frage"]], [1, 4, 7, 8])
        self.assertEqual(pe.liste(p).count("OFFEN"), 4)
        self.assertNotIn("None", pe.liste(p))

    def test_nur_zwei_lautsprecher_ohne_sub(self):
        e = beispiel()
        del e["einzeln"]["Sub"], e["schaltung"]["Sub"]
        e["schaltung"]["Alle"] = ["R", "L"]
        self.assertEqual(len(pe.entwurf(e)["schritte"]), 7)

    def test_kein_raten(self):
        for k, v in (("plaetze", []), ("plaetze", ["P02", "P02"]), ("plaetze", ["../P01", "P02"]),
                     ("hauptplatz", "P04"), ("ziel", "Zeit"), ("tuer", None), ("einzeln", {"L": 1}),
                     ("schaltung", {"L": ["L", "L"]}), ("schaltung", []), ("freigabe", True)):
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                pe.entwurf({**beispiel(), k: v})
        for section, key, wrong in (("einzeln", "Sub", 1), ("schaltung", "L", ["Z"]),
                                    ("schaltung", "R", "R"), ("schaltung", "L", ["L", "L"])):
            e = beispiel()
            e[section][key] = wrong
            with self.assertRaises(ValueError):
                pe.entwurf(e)

    def test_nachtraegliche_zuordnung_auch_mit_neuer_summe_abgelehnt(self):
        e = beispiel()
        e["einzeln"]["L"] = None
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp).resolve() / "Plan.json"
            for feld, wert in (("frage", None), ("aktiv", ["L"]), ("kanal", "L"), ("nr", True)):
                with self.subTest(feld=feld):
                    p = pe.entwurf(e)
                    p["schritte"][0][feld] = wert
                    raw = ps.kodieren(p)
                    datei.write_bytes(raw)
                    with self.assertRaises(ValueError):
                        messkern.plan_lesen(datei, ps.summe(raw))

    def test_schreiben_lesen_und_stiller_kern(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp).resolve() / "Entwurf"
            quelle = ordner.parent / "Vorlage.json"
            quelle.write_bytes(ps.kodieren(beispiel()))
            sha = pe.erstellen(quelle, ordner)
            z = ordner / "Plan.json"
            raw = z.read_bytes()
            self.assertEqual(pe.vorschau(z, sha), pe.entwurf(beispiel()))
            self.assertEqual((ordner / "Schritte.txt").read_text(encoding="utf8"), pe.liste(pe.entwurf(beispiel())))
            self.assertEqual((ordner / "Eingabe.json").read_bytes(), quelle.read_bytes())
            self.assertEqual(messkern.plan_lesen(z, sha), pe.entwurf(beispiel()))
            with self.assertRaises(FileExistsError):
                pe.erstellen(quelle, ordner)
            self.assertEqual(z.read_bytes(), raw)
            p = ps.objekt(raw)
            p["schritte"][2]["kanal"] = "Alle"
            z.write_bytes(ps.kodieren(p))
            with self.assertRaises(RuntimeError):
                pe.vorschau(z, sha)
            with self.assertRaises(ValueError):
                pe.vorschau(z, ps.summe(z.read_bytes()))

    def test_ungueltige_quelle_erzeugt_keinen_ordner(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp).resolve() / "Entwurf"
            q = ordner.parent / "E.json"
            q.write_bytes(b'{"ziel": "x", "ziel": "y"}')
            with self.assertRaisesRegex(ValueError, "Doppelter"):
                pe.erstellen(q, ordner)
            self.assertFalse(ordner.exists())
