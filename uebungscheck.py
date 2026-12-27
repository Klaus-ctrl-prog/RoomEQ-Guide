"""Read-only readiness and receipt checks for the silent exercise.

The UI owns one timer. Only the original session can write exercise steps.
The lock and event log live beside the user-wide practice lock.
"""

import json
import os
import re
import stat
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pausenstand as ps
from automatik import FEHLER
from texte import tr

ABSTAND = 2
DAUER = 3600
PRUEFUNGEN = 1 + DAUER // ABSTAND


def referenz(datei, plan):
    """Use a separately chosen reference. Never derive trust from the plan itself."""
    quelle = ps.lokal(Path(datei))
    if quelle == ps.lokal(Path(plan)) or quelle.stat().st_size > 1024:
        raise ValueError(tr("Getrennte Prüfdatei erforderlich."))
    text = ps.lesen(quelle).decode("utf-8-sig").strip()
    treffer = re.fullmatch(r"([a-fA-F0-9]{64})(?:[ \t]+[*]?([^\r\n]+))?", text)
    if not treffer or treffer[2] not in (None, Path(plan).name):
        raise ValueError(tr("Getrennte Prüfdatei erforderlich."))
    return treffer[1].lower()


def _merkmal(pfad):
    s = pfad.lstat()
    if (
        stat.S_ISLNK(s.st_mode)
        or getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or (
            not stat.S_ISDIR(s.st_mode)
            and (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1)
        )
    ):
        raise ValueError(tr("Speicherort umgeleitet."))
    return s.st_dev, s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size


def spuren(a):
    # Old blocks referenced by the latest checkpoint are checked as well.
    werte = {}
    for p in (
        a.ordner,
        a.datei,
        a.ordner / "Stand.json",
        a.ordner / "Stand-0000" / "Plan.json",
    ):
        werte[p] = _merkmal(ps.lokal(p))
    for ref in [*a.bloecke, a._ref]:
        basis = ps.lokal(a.ordner / f"Stand-{ref['nr']:04}")
        werte[basis] = _merkmal(basis)
        for p in basis.iterdir():
            werte[p] = _merkmal(p)
            if p.is_dir():
                for datei in p.iterdir():
                    werte[datei] = _merkmal(datei)
    return werte


def eintrag(a, schritt=None, auslassen=None):
    if not a.anzahl:
        return
    s = a.plan["schritte"][a.anzahl - 1]
    p = a.stand / (s["block"] + "_manifest.json")
    wert = ps.objekt(ps.lesen(p))["entries"][-1]
    offen = a.plan["modul"] == "einzelantworten" and bool(s["frage"])
    status = "open" if offen else ("skipped" if auslassen else "completed")
    if (
        wert["measurement_name"] != s.get("messname", s["id"])
        or wert["position_id"] != s["position"]
        or wert["channel"] != s.get("rew_ausgang", s["kanal"])
        or wert["audio"] is not None
        or wert["rew_write"] is not None
        or wert["uuid"] is not None
        or (schritt is not None and (schritt != s or wert["status"] != status))
    ):
        raise ValueError(tr("Letzter Schritt passt nicht zum Plan."))


class Kontrolle:
    def __init__(self, a, uhr=time.monotonic):
        self.a = a
        self.uhr = uhr
        self.beginn = uhr()
        self.nr = 0
        self.zustand = ""
        self.vorher = None
        self.aktiv = True
        self.fehler = None
        self.block = ExitStack()
        basis = ps.SPERRE.parent
        self.log = basis / "Pruefungen" / (uuid4().hex + ".jsonl")
        try:
            info = _merkmal(ps.lokal(a.ordner))
            ident = ps.summe(
                ps.kodieren(info[:2] if info[1] else os.path.normcase(str(a.ordner)))
            )
            self.besitz = self.block.enter_context(
                ps.sperre(basis / ("Probe-" + ident + ".lock"))
            )
            ps.lokal(self.log).parent.mkdir(exist_ok=True, parents=True)
            self._schreiben("start")
        except FEHLER:
            self.beenden("belegt")
            return
        self.pruefen()

    def _schreiben(self, grund):
        zeile = {
            "zeit": datetime.now(UTC).isoformat(),
            "grund": grund,
            "pruefungen": self.nr,
            "schritt": self.a.anzahl,
        }
        with ps.lokal(self.log).open("xb" if grund == "start" else "ab") as f:
            f.write(ps.kodieren(zeile))

    def beenden(self, grund="stopp"):
        if not self.aktiv:
            return
        self.aktiv = False
        try:
            if grund != "belegt":
                self._schreiben(grund)
        except FEHLER:
            grund = "protokoll"
        try:
            self.block.close()
        except FEHLER:
            grund = "sperre"
        self.zustand = grund

    def pruefen(self, *, sofort=False, schritt=None, auslassen=None):
        if not self.aktiv:
            return False
        if self.uhr() - self.beginn >= DAUER or self.nr >= PRUEFUNGEN:
            self.beenden("zeit")
            return False
        self.nr += 1
        try:
            self.besitz()
            neu = spuren(self.a)
            if sofort or self.vorher != neu:
                self.a._stand_pruefen(kopie=False)
                eintrag(self.a, schritt, auslassen)
                if spuren(self.a) != neu:
                    raise FileNotFoundError
                self.vorher = neu
            if schritt is not None:
                self.fehler = None
                self._schreiben("ausgelassen" if auslassen else "gespeichert")
            if not self.a.aktuell:
                self.beenden("fertig")
                return self.zustand == "fertig"
            if self.zustand != "bereit":
                self._schreiben("bereit")
            self.zustand = "bereit"
            return True
        except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
            self.vorher = None
            if self.zustand == "warten" or schritt is not None:
                self.beenden("fehlt")
            else:
                self.zustand = "warten"
                try:
                    self._schreiben("warten")
                except FEHLER:
                    self.beenden("protokoll")
        except FEHLER:
            self.beenden("widerspruch")
        return False

    def fehlgeschlagen(self, exc):
        if not self.aktiv:
            return
        art = type(exc).__name__
        if self.fehler == art:
            self.beenden("wiederholt")
            return
        self.fehler = art
        try:
            self._schreiben("wiederholen")
        except FEHLER:
            self.beenden("protokoll")

    def hinweis(self):
        if self.zustand == "bereit":
            return tr("Bereit · Start nur durch dich.")
        if self.zustand == "warten":
            return tr("Datei fehlt oder wird geschrieben. Bitte warten.")
        if self.zustand == "zeit":
            return tr("Prüfzeit beendet. Gesicherten Stand neu öffnen.")
        if self.zustand == "belegt":
            return tr("Nicht OK · Andere Übung aktiv oder Sperre nicht verfügbar.")
        if self.zustand == "wiederholt":
            return tr("Nicht OK · Zweiter Fehler. Stand prüfen und neu öffnen.")
        if self.zustand == "fertig":
            return tr("Probe abgeschlossen.")
        if self.zustand == "protokoll":
            return tr("Nicht OK · Protokoll nicht gesichert. Stand prüfen.")
        if self.zustand == "fehlt":
            return tr("Nicht OK · Datei weiterhin unvollständig. Stand prüfen.")
        return tr("Nicht OK · Stand widersprüchlich. Anhalten und Sicherung prüfen.")
