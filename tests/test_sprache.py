"""Check the catalogue and both languages with real controls and simulated paths."""
import ast
import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import abstand
import pausenstand as ps
import planprobe
import prueffenster
import texte


class Language(unittest.TestCase):
    def test_catalogue(self):
        for de, en in texte.EN.items():
            self.assertTrue(en.strip())
            self.assertEqual(de.count("{}"), en.count("{}"), de)
        for name in ("uebungscheck", "automatik", "planwahl", "planprobe", "abstand", "messkern", "pausenstand", "planersteller"):
            tree = ast.parse((BASE / (name + ".py")).read_text("utf8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if isinstance(node.func, ast.Name) and node.func.id == "tr":
                    key = node.args[0]
                    if isinstance(key, ast.Constant):
                        self.assertIn(key.value, texte.EN)
                        self.assertEqual(key.value.count("{}"), len(node.args)-1, key.value)
                for k in node.keywords:
                    if k.arg in {"text", "title"} and isinstance(k.value, ast.Constant):
                        self.fail(f"{name} line {k.value.lineno} · untranslated label")
                if isinstance(node.func, ast.Name) and node.func.id in (
                        "ValueError", "RuntimeError", "TypeError", "OSError") and node.args:
                    self.assertNotIsInstance(node.args[0], (ast.Constant, ast.JoinedStr))

    def test_both(self):
        with tempfile.TemporaryDirectory() as tmp:
            for code in ("de", "en"):
                exercise(Path(tmp).resolve(), code)


def exercise(base, code, shot=None):
    with patch.object(texte, "sprache", "de"), patch.object(ps, "SPERRE", base/"test.lock"), \
            patch.dict(os.environ, {"LOCALAPPDATA": str(base)}), \
            patch.object(socket.socket, "connect", side_effect=AssertionError("network")):
        win = prueffenster.neu()
        errors = []
        prueffenster.fehler(win, lambda t, v, tb: errors.append(v))
        try:
            f = planprobe.Fenster(win)
            f.sprache(code)
            title = ("RoomEQ Plan – Übungsversion" if code == "de"
                     else "RoomEQ Plan – Practice Edition")
            assert win.title() == f.titel.cget("text") == title
            def dialog(title):
                raise AssertionError(title)
            f.ordnerwahl = dialog
            f.auswahl.wechsel("Stereo")
            if shot:
                shot(win, code, "plan")
            f.auswahl.sichern()
            assert f.a and f.a.anzahl == 0, f.info.get()
            footer = ("Stille Übung · automatische Prüfung läuft" if code == "de"
                      else "Silent practice · Automatic check running")
            assert f.hinweis.cget("text") == footer
            if shot:
                shot(win, code, "step")
            first = f.a
            f.weiter(False, bestaetigt=True)
            f.pause()
            if shot:
                shot(win, code, "resume")
            f.weiterknopf.invoke()
            assert f.a and f.a.anzahl == 1 and f.ort_offen, f.info.get()
            f.ort_bestaetigen()
            f.sprache("de" if code == "en" else "en")
            assert f.a.anzahl == 1 and f.a.aktuell["kanal"] == "R"
            f.sprache(code)
            f.weiter(False, bestaetigt=True)
            assert f.a.anzahl == 2 and f.ort_offen
            if shot:
                shot(win, code, "position")
            f.stopp_klick()
            assert f.a is None and ps.pruefen(first.ordner)[1]["nr"] == 2
            assert not errors, errors
            f.weiterknopf.invoke()
            assert f.a and f.a.anzahl == 2
            for _ in range(12):
                f.ort_bestaetigen()
                f.weiter(False, bestaetigt=True)
            assert f.a.aktuell is None
            assert not list(first.ordner.rglob("*.wav"))
            assert texte.tr("Ablauf bestätigt") in f.info.get()
            assert texte.tr("Nicht prüfbar. Mindestens zwei Orte für diesen Kanal nötig.") == abstand.hinweis([], "")
        finally:
            win.destroy()
