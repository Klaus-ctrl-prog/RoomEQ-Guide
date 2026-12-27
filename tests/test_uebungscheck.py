"""Read-only checks and interruption handling. No devices or live sessions."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from test_messkern import plan

import messkern
import pausenstand as ps
import uebungscheck as check


class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(ps, "SPERRE", self.tmp / "test.lock"))
        self.datei = self.tmp / "Plan.json"
        self.datei.write_bytes(ps.kodieren(plan()))
        self.soll = ps.summe(self.datei.read_bytes())
        self.a = messkern.Sitzung(self.datei, self.soll, self.tmp / "Sitzung", neu=True)
        self.zeit = 0

    def neu(self):
        k = check.Kontrolle(self.a, uhr=lambda: self.zeit)
        self.addCleanup(k.beenden)
        return k

    def gruende(self, k):
        return [json.loads(x)["grund"] for x in k.log.read_bytes().splitlines()]

    def test_inaktiv_dann_zeitgrenze(self):
        k = self.neu()
        with patch.object(ps, "lesen", side_effect=AssertionError("Rehash")):
            for t in [2, 4, 60, 1200, 2400, 3599]:
                self.zeit = t
                self.assertTrue(k.pruefen())
            self.zeit = 3600
            self.assertFalse(k.pruefen())
        self.assertEqual(self.gruende(k), ["start", "bereit", "zeit"])
        self.assertEqual(self.a.anzahl, 0)

    def test_obergrenze(self):
        k = self.neu()
        k.nr = check.PRUEFUNGEN - 1
        self.assertTrue(k.pruefen())
        self.assertFalse(k.pruefen())
        self.assertEqual(k.zustand, "zeit")

    def test_gleicher_fehler_haelt_an(self):
        k = self.neu()
        k.fehlgeschlagen(OSError())
        self.assertTrue(k.aktiv)
        k.fehlgeschlagen(OSError())
        self.assertFalse(k.pruefen())
        self.assertEqual(
            self.gruende(k), ["start", "bereit", "wiederholen", "wiederholt"]
        )

    def test_unfertig_dann_vollstaendig(self):
        k = self.neu()
        pfad = self.a.ordner / "Stand.json"
        vorher = pfad.read_bytes()
        pfad.write_bytes(vorher[:8])
        self.assertFalse(k.pruefen())
        self.assertEqual(k.zustand, "warten")
        pfad.write_bytes(vorher)
        self.assertTrue(k.pruefen())
        self.assertTrue(k.pruefen())
        self.assertEqual(self.gruende(k), ["start", "bereit", "warten", "bereit"])
        self.assertEqual(self.a.anzahl, 0)

    def test_widerspruch_sperrt_sofort_ohne_kopie(self):
        k = self.neu()
        p = self.a.ordner / "Stand-0000" / "Pause.json"
        p.write_bytes(p.read_bytes() + b" ")
        vorher = {
            x.relative_to(self.a.ordner): x.read_bytes()
            for x in self.a.ordner.rglob("*")
            if x.is_file()
        }
        for _ in range(3):
            self.assertFalse(k.pruefen())
        self.assertEqual(self.gruende(k), ["start", "bereit", "widerspruch"])
        self.assertEqual(
            vorher,
            {
                x.relative_to(self.a.ordner): x.read_bytes()
                for x in self.a.ordner.rglob("*")
                if x.is_file()
            },
        )

    def test_plan_trotz_gleicher_groesse_und_zeit_vor_klick_erneut_pruefen(self):
        k = self.neu()
        info = self.datei.stat()
        self.datei.write_bytes(self.datei.read_bytes().replace(b"P01", b"P02"))
        os.utime(self.datei, ns=(info.st_atime_ns, info.st_mtime_ns))
        self.assertFalse(k.pruefen(sofort=True))
        self.assertEqual(k.zustand, "widerspruch")

    def test_unabhaengige_referenz(self):
        p = self.tmp / "Beleg.sha256"
        for text in (self.soll, self.soll.upper() + " *Plan.json\n"):
            p.write_text(text, encoding="utf-8-sig")
            self.assertEqual(check.referenz(p, self.datei), self.soll)
        for text in (
            "",
            self.soll + "  Andere.json",
            self.soll + "\n" + self.soll,
            "x" * 1200,
        ):
            p.write_text(text, encoding="utf8")
            self.assertRaises(ValueError, check.referenz, p, self.datei)
        self.assertRaises(ValueError, check.referenz, self.datei, self.datei)

    def test_falsche_zuordnung_nach_schritt(self):
        k = self.neu()
        s = self.a.aktuell
        assert s is not None
        self.a.weiter(s["id"], s["kanal"], s["tuer"])
        self.assertFalse(
            k.pruefen(sofort=True, schritt=self.a.aktuell, auslassen=False)
        )
        self.assertEqual(k.zustand, "widerspruch")

    def test_prozessabbruch_loest_sperre(self):
        code = """
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import messkern, pausenstand as ps, uebungscheck
datei, ordner, schloss = map(Path,sys.argv[1:])
ps.SPERRE = schloss
a = messkern.Sitzung(datei,ps.summe(datei.read_bytes()),ordner,neu=False)
k = uebungscheck.Kontrolle(a)
assert k.zustand == "bereit", k.zustand
os._exit(23)
"""
        r = subprocess.run(
            [
                sys.executable,
                "-IB",
                "-c",
                code,
                str(self.datei),
                str(self.a.ordner),
                str(ps.SPERRE),
            ],
            cwd=BASE,
            timeout=20,
            check=False,
        )
        self.assertEqual(r.returncode, 23)
        k = self.neu()
        self.assertEqual(k.zustand, "bereit")
        self.assertEqual(self.a.anzahl, 0)

    def test_verlorene_sperre(self):
        k = self.neu()

        def verloren():
            raise RuntimeError

        k.besitz = verloren
        self.assertFalse(k.pruefen())
        self.assertFalse(k.aktiv)
