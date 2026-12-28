"""Geführte Auswahl für die stille Übung in RoomEQ Plan. Keine Geräte- oder REW-Aufrufe."""
import automatik
from pathlib import Path
from tkinter import ttk
from uuid import uuid4

import pausenstand as ps
import planersteller
import texte
from texte import tr

VORLAGEN = ("Stereo", "Stereo mit Subwoofer")


def merkpfad():
    return ps.appdir() / "Auswahl.json"


def auswahl():
    try:
        wert = automatik.lesen("Auswahl.json")
        if wert:
            e = vorschlag(wert["anlage"], wert["anzahl"])
            if wert["hauptplatz"] in e["plaetze"]:
                e["hauptplatz"] = wert["hauptplatz"]
                return wert["anlage"], e
    except automatik.FEHLER:
        pass
    return VORLAGEN[0], vorschlag(VORLAGEN[0])


def letzte():
    return auswahl()[0]


def merken(name, e=None):
    if name not in VORLAGEN:
        raise ValueError(tr("Vorlage unbekannt."))
    e = e or vorschlag(name)
    automatik.merken("Auswahl.json", {"anlage": name, "anzahl": len(e["plaetze"]),
                                       "hauptplatz": e["hauptplatz"]})


def vorschlag(name, anzahl=7):
    if name not in VORLAGEN[:2] or type(anzahl) is not int or not 1 <= anzahl <= 99:
        raise ValueError(tr("Stereo mit 1 bis 99 Plätzen wählen."))
    kanaele = ["L", "R"] + (["Sub"] if name == VORLAGEN[1] else [])
    return {
        "plaetze": [f"P{i:02}" for i in range(1, anzahl + 1)],
        "hauptplatz": "P01", "tuer": "geschlossen", "ziel": "Einzelantworten",
        "einzeln": dict.fromkeys(kanaele, True),
        "schaltung": {**{k: [k] for k in kanaele}, "Alle": kanaele},
    }


def speichern(eingabe, ordner):
    """Nur für lokal entworfene Übungen. Vorschau vor und nach dem Schreiben abgleichen."""
    erwartet = ps.kodieren(planersteller.entwurf(eingabe))
    ziel = Path(ordner).absolute() / ("Entwurf-" + uuid4().hex[:12])
    if ps.lokal(ziel).resolve() != ziel:
        raise ValueError(tr("Lokalen Ordner ohne Verknüpfung wählen."))
    ziel.mkdir()
    quelle = ziel / "Wunsch.json"
    ps._neu(quelle, ps.kodieren(eingabe))
    sha = planersteller.erstellen(quelle, ziel / "Plan")
    pfad = ziel / "Plan" / "Plan.json"
    if sha != ps.summe(erwartet) or ps.lesen(pfad) != erwartet:
        raise RuntimeError(tr("Plan stimmt nicht mit der Vorschau überein."))
    return pfad, sha


class Auswahl:
    def __init__(self, fenster):
        self.f = fenster
        self.name, self.e = auswahl()

    def anzeigen(self):
        f = self.f
        f.leeren()
        f.vorlagen = True
        f.startseite = False
        f.zeile(0, tr("Welche Anlage möchtest du üben?"), True)
        box = f.reihe(1)
        for name in VORLAGEN:
            ttk.Button(box, text=("✓ " if self.name == name else "") + tr(name),
                       command=lambda n=name: self.wechsel(n)).pack(side="left", padx=2)
        e = self.e
        p = planersteller.entwurf(e)
        offen = sum(bool(s["frage"]) for s in p["schritte"])
        f.zeile(2, tr("{} Plätze · Hauptplatz {} · Tür {}", len(e["plaetze"]), e["hauptplatz"], tr(e["tuer"])))
        f.zeile(3, tr("{} · {} Schritte · {} offen", tr(e["ziel"]), len(p["schritte"]), offen))
        f.zeile(4, tr("Simuliert · ") + " / ".join(
            k + (tr(" einzeln") if v else tr(" ungeklärt")) for k, v in e["einzeln"].items()))
        if e["ziel"] == "Einzelantworten mit Kontrolle":
            text = "gemeinsam" if e["schaltung"]["Alle"] else "ungeklärt"
            f.zeile(5, tr("Kontrolle · ") + tr(text))
        box = f.reihe(6)
        for label, callback in ((tr("Plätze"), self.plaetze), (tr("Hauptplatz"), self.hauptplatz),
                                (tr("Tür"), self.tuer), (tr("Ziel"), self.ziel), (tr("Schaltung"), self.wege)):
            ttk.Button(box, text=label, command=callback).pack(side="left", padx=2)
        f.aktion(7, tr("Passt, weiter"), self.sichern)
        box = f.reihe(8)
        ttk.Button(box, text=tr("Erweitert"), command=self.erweitert).pack(side="left")
        if f.funde or f.fehler:
            ttk.Button(box, text=tr("Zurück"), command=f.beginn).pack(side="right")
        f.info.set(tr("Nur eine Übung. Alle Schaltungen sind Beispiele. Unbekannte Wege offen lassen."))

    def wechsel(self, name):
        if name != self.name:
            self.name = name
            alt = self.e
            self.e = vorschlag(name, len(alt["plaetze"]))
            self.e["hauptplatz"] = alt["hauptplatz"]
        self.anzeigen()

    def frage(self, titel, werte, aktuell, fertig):
        f = self.f
        f.leeren()
        f.zeile(0, titel, True)
        auswahl = ttk.Combobox(f.seite, values=[texte.wert(v) for v in werte], state="readonly")
        auswahl.current(werte.index(aktuell))
        auswahl.grid(row=1, column=0, sticky="ew", pady=10)
        f.aktion(2, tr("Übernehmen"), lambda: fertig(werte[auswahl.current()]))
        ttk.Button(f.reihe(3), text=tr("Zurück"), command=self.anzeigen).pack(side="left")

    def setzen(self, feld, wert):
        self.e[feld] = wert
        self.anzeigen()

    def plaetze(self):
        def setzen(wert):
            orte = vorschlag(self.name, int(wert))["plaetze"]
            if self.e["hauptplatz"] not in orte:
                self.e["hauptplatz"] = orte[0]
            self.setzen("plaetze", orte)
        self.frage(tr("Wie viele Plätze?"), [str(i) for i in range(1, 100)],
                   str(len(self.e["plaetze"])), setzen)

    def hauptplatz(self):
        self.frage(tr("Wo ist der Hauptplatz?"), self.e["plaetze"], self.e["hauptplatz"],
                   lambda x: self.setzen("hauptplatz", x))

    def tuer(self):
        self.frage(tr("Wie steht die Tür?"), ["offen", "geschlossen"], self.e["tuer"],
                   lambda x: self.setzen("tuer", x))

    def ziel(self):
        self.frage(tr("Was möchtest du üben?"), ["Einzelantworten", "Einzelantworten mit Kontrolle"],
                   self.e["ziel"], lambda x: self.setzen("ziel", x))

    def wege(self):
        keys = list(self.e["einzeln"])
        if self.e["ziel"] == "Einzelantworten mit Kontrolle":
            keys.append("Alle")
        self.frage(tr("Welchen Weg möchtest du ändern?"), keys, keys[0], self.weg)

    def weg(self, k):
        def setzen(wert):
            aktiv = wert == "Ja"
            if k != "Alle":
                self.e["einzeln"][k] = True if aktiv else None
            self.e["schaltung"][k] = soll if aktiv else None
            self.anzeigen()
        soll = list(self.e["einzeln"]) if k == "Alle" else [k]
        self.frage(tr("Spielt genau diese Auswahl? ") + " + ".join(soll),
                   ["Ja", "Nein oder unklar"],
                   "Ja" if self.e["schaltung"][k] == soll else "Nein oder unklar", setzen)

    def erweitert(self):
        f = self.f
        f.leeren()
        f.vorlagen = False
        f.startseite = False
        f.vorlage = None
        f.optionen = True
        f.zeile(0, tr("Erweitert"), True)
        f.aktion(1, tr("Eigener Ordner und Signalweg"), lambda: self.sichern(eigen=True))
        f.aktion(2, tr("Vorhandener Plan oder Fortsetzung"), f.fremd)
        ttk.Button(f.reihe(3), text=tr("Zurück"), command=self.anzeigen).pack()
        f.info.set(tr("Nur für eigene Ordner oder getrennt geprüfte Pläne."))

    def sichern(self, eigen=False):
        f = self.f
        try:
            if eigen:
                pfad = f.ordnerwahl(tr("Ordner für einen neuen Übungsplan wählen"))
                if not pfad:
                    return
            else:
                pfad = automatik.basis()
                pfad.mkdir(parents=True, exist_ok=True)
            datei, sha = speichern(self.e, pfad)
            if not eigen:
                a = automatik.anlegen(datei, sha)
        except automatik.FEHLER as exc:
            f.info.set(tr("Nicht OK · Kein bestätigter Entwurf. {}", texte.problem(exc)))
            return
        f.plan.set(str(datei))
        f.soll.set(sha)
        if eigen:
            f.einstieg(self.name)
            return
        f.vorlage = self.name
        f.oeffnen(a, automatisch=True, neu=True)
