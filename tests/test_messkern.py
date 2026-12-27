"""Stille Probe. Ausschließlich temporäre Arbeitskopien und künstliche Pläne."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import messkern as k
import pausenstand as ps


def plan():
    return {"format": "hifi-messplan/entwurf-2", "modul": "wohnzimmer", "revision": 1,
                "quellen": [{"datei": "probe.txt", "sha256": "a" * 64}],
                "verwendung": "nur offline", "freigabe": False, "sperre": "spatial-rew-benutzerweit",
                "tuer": "geschlossen", "dynamic_eq": "entfällt", "schritte": [
                    {"nr": i, "quelle_zeile": i, "position": "P01", "kanal": ch, "tuer": "geschlossen", "block": "B1",
                         "zustand": "2.0", "saxx": "aus", "stopfen": "drin", "art": "pflicht",
                         "messname": f"P01_{ch}", "id": f"B1.P01_{ch}"}
                    for i, ch in enumerate(("L", "R"), 1)
                ]}


class Kern(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.enterContext(patch.object(ps, "SPERRE", self.root / "probe.lock"))
        self.ordner = self.root / "Sitzung"
        self.datei = self.root / "Plan.json"
        self.schreiben(plan())

    def schreiben(self, p):
        self.datei.write_bytes(json.dumps(p).encode())
        self.sha = hashlib.sha256(self.datei.read_bytes()).hexdigest()

    def start(self, neu=False):
        return k.Sitzung(self.datei, self.sha, self.ordner, neu=neu)

    def test_pause_neustart_urteil_und_abschluss(self):
        a = self.start(True)
        self.assertEqual(a.aktuell["id"], "B1.P01_L")
        a.weiter("B1.P01_L", "L", "geschlossen")
        self.assertIsNone(a.urteil)
        b = self.start()
        self.assertEqual(b.aktuell["kanal"], "R")
        b.weiter("B1.P01_R", "R", "geschlossen")
        self.assertEqual(b.urteil, "OK")
        self.assertIsNone(self.start().aktuell)
        self.assertTrue((b.stand / "Abschluss.json").is_file())
        with self.assertRaises(RuntimeError):
            b.weiter("B1.P01_R", "R", "geschlossen")
        with self.assertRaises(RuntimeError):
            self.start(True)

    def test_kein_veralteter_schritt(self):
        a, b = self.start(True), self.start()
        a.weiter("B1.P01_L", "L", "geschlossen")
        with self.assertRaisesRegex(RuntimeError, "Stand"):
            b.weiter("B1.P01_L", "L", "geschlossen")
        self.assertEqual(self.start().anzahl, 1)

    def test_falscher_kanal_tuer_und_zu_laut_stoppen(self):
        a = self.start(True)
        for args in [("R", "geschlossen"), ("L", "offen")]:
            with self.assertRaises(RuntimeError):
                a.weiter("B1.P01_L", *args)
        for key in ("auslassen", "zu_laut"):
            with self.assertRaises(RuntimeError):
                a.weiter("B1.P01_L", "L", "geschlossen", **{key: True})
        self.assertEqual(self.start().anzahl, 0)

    def test_ungueltige_plaene(self):
        for key, val in [("freigabe", True), ("tuer", "offen"), ("sperre", None)]:
            p = plan()
            p[key] = val
            self.schreiben(p)
            with self.assertRaises(ValueError):
                self.start(True)
        for key, val in [("id", "B1.P01_L"), ("messname", "../x"), ("nr", 1),
                         ("kanal", "L"), ("messname", "CON")]:
            p = plan()
            p["schritte"][1][key] = val
            self.schreiben(p)
            with self.assertRaises(ValueError):
                self.start(True)
        self.assertFalse(self.ordner.exists())

    def test_plan_geaendert_auch_mit_neuer_summe(self):
        a = self.start(True)
        p = plan()
        p["revision"] = 2
        self.schreiben(p)
        with self.assertRaisesRegex(RuntimeError, "Plan"):
            a.weiter("B1.P01_L", "L", "geschlossen")
        with self.assertRaisesRegex(RuntimeError, "Plan"):
            self.start()

    def test_beleg_notiz_und_manifest_bleiben_im_konflikt_erhalten(self):
        a = self.start(True)
        a.weiter("B1.P01_L", "L", "geschlossen")
        for name in ("Pause.json", "B1_manifest.json", "B1_manifest.json.integritaet",
                     "notes_B1/P01_L.txt"):
            f = a.stand / name
            raw = f.read_bytes()
            f.write_bytes(raw + b" ")
            with self.assertRaisesRegex(RuntimeError, "Kopie"):
                self.start()
            self.assertEqual(f.read_bytes(), raw + b" ")
            self.assertTrue(any(x.read_bytes() == raw + b" " for x in
                                self.ordner.glob("Konflikt-*/" + f.name)))
            f.write_bytes(raw)
        (a.stand / "B1_manifest.json.integritaet").unlink()
        with self.assertRaisesRegex(RuntimeError, "fehlt"):
            self.start()

    def test_fremder_ordner_und_zusatzdatei(self):
        a = self.start(True)
        (a.stand / "fremd").touch()
        with self.assertRaises(RuntimeError):
            self.start()

    def test_sperre(self):
        a = self.start(True)
        with ps.sperre(), self.assertRaises(RuntimeError):
            a.weiter("B1.P01_L", "L", "geschlossen")
        self.assertEqual(self.start().anzahl, 0)

    def test_kurze_lesesperre_auf_stand(self):
        a = self.start(True)
        publish = os.replace
        marker = self.ordner / "Stand.json"
        for index, channel in enumerate(("L", "R"), 1):
            calls = []

            def busy(src, dst, calls=calls, index=index):
                if dst == marker:
                    calls.append(src)
                    if len(calls) == index:
                        if os.name == "nt":
                            with marker.open("rb"):
                                return publish(src, dst)
                        error = PermissionError()
                        error.winerror = 32
                        raise error
                return publish(src, dst)

            with patch.object(os, "replace", busy):
                a.weiter(f"B1.P01_{channel}", channel, "geschlossen")
            self.assertEqual(len(calls), 3)
            self.assertEqual(calls[index - 1], calls[index])
            self.assertEqual(a.anzahl, index)
            self.assertEqual(self.start().anzahl, index)
            self.assertIsNone(ps.objekt(marker.read_bytes())["stand"]["ausstehend"])

    def test_stand_bleibt_gesperrt_oder_aendert_sich(self):
        for case, expected in (("busy", 2), ("changed", 1), ("plan", 1), ("temp", 1), ("full", 1)):
            with self.subTest(case=case):
                self.schreiben(plan())
                self.ordner = self.root / case
                a = self.start(True)
                marker = self.ordner / "Stand.json"
                calls = []

                def block(src, dst, calls=calls, case=case, marker=marker):
                    calls.append(src)
                    self.assertEqual(dst, marker)
                    if case == "full":
                        raise OSError(28, "full")
                    if case == "temp":
                        src.write_bytes(b"external")
                    if case == "changed":
                        marker.write_bytes(b"external")
                    if case == "plan":
                        self.datei.write_bytes(b"changed")
                    error = PermissionError()
                    error.winerror = 5
                    raise error

                with patch.object(os, "replace", block), self.assertRaises((RuntimeError, ValueError)):
                    a.weiter("B1.P01_L", "L", "geschlossen")
                self.assertEqual(len(calls), expected)
                self.assertEqual(a.anzahl, 0)
                self.assertFalse((self.ordner / "Stand-0001").exists())
                if case == "changed":
                    self.assertEqual(marker.read_bytes(), b"external")
                if case == "temp":
                    self.assertEqual(calls[0].read_bytes(), b"external")

    def test_abbruch_vor_und_nach_jeder_veroeffentlichung(self):
        publish = os.replace
        for n in (1, 2, 3):
            for danach in (False, True):
                with self.subTest(n=n, danach=danach):
                    self.ordner = self.root / f"lauf-{n}-{danach}"
                    a = self.start(True)
                    calls = []

                    def voll(src, dst, calls=calls, n=n, danach=danach):
                        calls.append(dst)
                        if len(calls) != n:
                            return publish(src, dst)
                        if danach:
                            publish(src, dst)
                        raise OSError(28, "kein Speicherplatz")

                    with patch.object(ps.os, "replace", voll), self.assertRaisesRegex(
                        RuntimeError, "Speicherplatz"
                    ):
                        a.weiter("B1.P01_L", "L", "geschlossen")
                    b = self.start()
                    self.assertEqual(b.anzahl, int(n == 3 or (danach and n == 2)))
                    schritt = b.aktuell
                    b.weiter(schritt["id"], schritt["kanal"], schritt["tuer"])
                    self.assertEqual(b.anzahl, int(n == 3 or (danach and n == 2)) + 1)

    def test_unbekannter_zweig_ist_keine_freigabe(self):
        p = plan()
        p.update(modul="smart453", fenster="geschlossen", heckklappe="geschlossen")
        p["schritte"] = [{"nr": 1, "id": "S001", "position": "M1", "kanal": None, "block": "B0",
                              "tuer": "geschlossen", "art": "optional", "frage": "R", "rew_ausgang": None,
                              "verdeck": "geschlossen", "quelle_zeile": 1,
                              "fenster": "geschlossen", "heckklappe": "geschlossen"}]
        self.schreiben(p)
        a = self.start(True)
        with self.assertRaisesRegex(RuntimeError, "offen"):
            a.weiter("S001", None, "geschlossen")
        a.weiter("S001", None, "geschlossen", auslassen=True)
        self.assertEqual(a.urteil, "Empfehlung")
        self.assertIsNone(a.aktuell)

    def test_sicherung_von_plan_und_beleg(self):
        a = self.start(True)
        archiv = a.stand / "Plan.json"
        self.assertEqual(archiv.read_bytes(), self.datei.read_bytes())
        a.weiter("B1.P01_L", "L", "geschlossen")
        info = json.loads((a.stand / "Pause.json").read_bytes())
        self.assertEqual(info["letzter"], "B1.P01_L")
        self.assertEqual(info["naechster"], "B1.P01_R")
        self.assertEqual(info["versuch"], 1)
        self.assertEqual(info["plan"], self.sha)
        self.assertEqual(info["dateien"]["B1_manifest.json"],
                         ps.summe((a.stand / "B1_manifest.json").read_bytes()))
        archiv.write_bytes(b"anderer Plan")
        with self.assertRaisesRegex(RuntimeError, "Plan"):
            self.start()
        with self.assertRaisesRegex(RuntimeError, "Plan"):
            a.weiter("B1.P01_R", "R", "geschlossen")

    def test_bedingung_bleibt_nach_pause_bindend(self):
        p = plan()
        p["bedingungen"] = {"Probe": "Nur bei Bedarf"}
        for s in p["schritte"]:
            s.update(art="bedingt", bedingung="Probe")
        self.schreiben(p)
        a = self.start(True)
        for choice in (None, 1, "nein", False):
            with self.assertRaisesRegex(RuntimeError, "Bedingung"):
                a.weiter("B1.P01_L", "L", "geschlossen", bedingt=choice)
        a.weiter("B1.P01_L", "L", "geschlossen", bedingt=False, auslassen=True)
        b = self.start()
        self.assertEqual(b.entscheidungen, {"Probe": False})
        with self.assertRaisesRegex(RuntimeError, "Bedingung"):
            b.weiter("B1.P01_R", "R", "geschlossen", bedingt=True)
        b.weiter("B1.P01_R", "R", "geschlossen", bedingt=False, auslassen=True)
        self.assertEqual(b.urteil, "Empfehlung")

    def test_keine_fremden_oder_unvollstaendigen_plaene(self):
        for key, value in (("modul", "anderes"), ("revision", True), ("quellen", []),
                           ("dynamic_eq", "unbekannt"), ("extra", float("nan"))):
            p = plan()
            p[key] = value
            self.schreiben(p)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.start(True)
        for raw in (b'{"format":1,"format":2}', b"[]", b"{", b"\xff"):
            self.datei.write_bytes(raw)
            self.sha = ps.summe(raw)
            with self.assertRaises(ValueError):
                self.start(True)
        self.assertFalse(self.ordner.exists())

    def test_abbruchreste_im_arbeitsordner_bleiben_unberuehrt(self):
        a = self.start(True)
        rest = self.ordner / "rest.tmp"
        rest.write_bytes(b"Rest")
        (self.ordner / "Entwurf-alt").mkdir()
        a.weiter("B1.P01_L", "L", "geschlossen")
        self.assertEqual(self.start().anzahl, 1)
        self.assertEqual(rest.read_bytes(), b"Rest")

    def test_geaenderte_notiz_waehrend_speicherung_stoppt(self):
        a = self.start(True)
        a.weiter("B1.P01_L", "L", "geschlossen")
        note = a.stand / "notes_B1" / "P01_L.txt"
        marke = ps._marke

        def eingriff(*args):
            marke(*args)
            note.write_bytes(b"anderer Inhalt")

        with patch.object(ps, "_marke", eingriff), self.assertRaisesRegex(RuntimeError, "Kopie"):
            a.weiter("B1.P01_R", "R", "geschlossen")
        self.assertFalse((self.ordner / "Stand-0002").exists())
        self.assertEqual(note.read_bytes(), b"anderer Inhalt")

    def test_alte_daten_nicht_aus_arbeitsspeicher_ueberschreiben(self):
        a = self.start(True)
        a.weiter("B1.P01_L", "L", "geschlossen")
        a.entscheidungen["zusatz"] = True
        with self.assertRaisesRegex(RuntimeError, "Stand"):
            a.weiter("B1.P01_R", "R", "geschlossen")
        self.assertEqual(self.start().anzahl, 1)

    def test_kein_kopieren_bei_fremdem_ordner(self):
        self.ordner.mkdir()
        with self.assertRaises(RuntimeError):
            self.start()
        self.assertEqual(list(self.ordner.iterdir()), [])

    def test_ohne_quellzeile_keine_ausfuehrung(self):
        p = plan()
        del p["schritte"][0]["quelle_zeile"]
        self.schreiben(p)
        with self.assertRaises(ValueError):
            self.start(True)
