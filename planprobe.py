"""One-page plan exercise. No audio, hardware discovery or network calls."""
import os
import re
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from uuid import uuid4

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import automatik
import uebungscheck
import fenster
import farben
import tkfarben
import messkern
import planwahl
import texte
from texte import tr


def aufbau(s):
    if "soll" in s:
        return tr("Geplante Lautsprecher · ") + " + ".join(s["soll"])
    if "zustand" in s:
        return tr("Stopfen {} · Subwoofer {} · Zustand {}", texte.wert(s["stopfen"]), texte.wert(s["saxx"]), s["zustand"])
    return tr("Verdeck {} · Fenster {} · Heckklappe {}", texte.wert(s["verdeck"]), texte.wert(s["fenster"]), texte.wert(s["heckklappe"]))


def meldung(a):
    if not a.urteil:
        return ""
    s = a.plan["schritte"][a.anzahl - 1]
    grund = tr("Ablauf bestätigt") if a.urteil == "OK" else tr("offene Zuordnung oder Auswahl prüfen")
    return f"{tr(a.urteil)} · {s['block']} / {s['position']} · {grund}"


def uebernehmen(a, kontrolliert, auslassen, *, freigabe=None):
    s = a.aktuell
    if not s:
        raise RuntimeError(tr("Übung abgeschlossen."))
    if not kontrolliert and not auslassen:
        raise RuntimeError(tr("Aufbau und Kanal zuerst bestätigen."))
    a.weiter(s["id"], s["kanal"], s["tuer"], auslassen=auslassen,
             bedingt=not auslassen if s["art"] == "bedingt" else None, freigabe=freigabe)


class Fenster:
    def __init__(self, root, plan="", soll=""):
        self.root = root
        self.a = None
        self.vorlagen = self.startseite = self.optionen = self.automatisch = False
        self.funde, self.fehler = [], []
        root.title(tr("RoomEQ Guide – Übungsversion"))
        self.p = farben.palette()
        tkfarben.apply(root, self.p)
        ttk.Style(root).configure("TButton", padding=(9, 6), font=("Segoe UI", 10))
        self.scale = max(1, float(root.tk.call("tk", "scaling")) * .75)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        self.plan = tk.StringVar(root, plan)
        self.soll = tk.StringVar(root, soll)
        self.eingang = tk.StringVar(root, "Eingang 1")
        self.ausgang = tk.StringVar(root, "Ausgang 1")
        self.info = tk.StringVar(root)
        self.kontrolle = self.wecker = None
        self.letzter_klick = None
        self.schreibt = False
        self.kopf = tk.Frame(root, bg=self.p["base"])
        self.kopf.grid(row=0, column=0, sticky="ew", padx=15, pady=(12, 4))
        self.titel = tk.Label(self.kopf, text=tr("RoomEQ Guide – Übungsversion"), fg=self.p["text"],
                 bg=self.p["base"], font=("Segoe UI", 13, "bold"))
        self.titel.pack(side="left")
        for code in ("de", "en"):
            ttk.Button(self.kopf, text=code.upper(), width=4,
                       command=lambda c=code: self.sprache(c)).pack(side="left", padx=(8, 0))
        self.stopp = tk.Button(self.kopf, text=tr("Zu laut · Stopp"), relief="flat", padx=10, pady=4, command=self.stopp_klick,
                               fg=self.p["bright"], bg=self.p["stop"], activeforeground=self.p["bright"], activebackground=self.p["stop"], highlightcolor=self.p["focus"], highlightthickness=2, highlightbackground=self.p["base"], font=("Segoe UI", 11, "bold"))
        self.stopp.pack(side="right")
        self.seite = tk.Frame(root, bg=self.p["base"])
        self.seite.grid(row=1, column=0, sticky="nsew", padx=18, pady=6)
        self.seite.columnconfigure(0, weight=1)
        self.status = tk.Label(root, textvariable=self.info, bg=self.p["field"], fg=self.p["text"],
                               justify="left", anchor="w", padx=16, pady=12, wraplength=int(610*self.scale), font=("Segoe UI", 10))
        self.status.grid(row=2, column=0, sticky="ew")
        self.hinweis = tk.Label(root, text=tr("Stille Übung ohne Messung · Unabhängig von Room EQ Wizard (REW)"), bg=self.p["base"],
                                fg=self.p["text"], font=("Segoe UI", 10), pady=4)
        self.hinweis.grid(row=3, column=0, sticky="ew")
        root.bind("<Escape>", lambda _: self.stopp_klick())
        root.protocol("WM_DELETE_WINDOW", self.schliessen)
        root.bind("<Destroy>", lambda e: self.anhalten("ende") if e.widget == root and self.kontrolle else None, add="+")
        self.vorlage = None
        self.ort_offen = False
        self.auswahl = planwahl.Auswahl(self)
        if plan or soll:
            self.einstieg()
        else:
            self.beginn()
        root.update_idletasks()
        w = max(int(680*self.scale), root.winfo_reqwidth())
        h = max(int(560*self.scale), root.winfo_reqheight())
        fenster.place(root, w, h, w, h)

    def sprache(self, code):
        texte.sprache = code
        gespeichert = True
        try:
            automatik.merken("Sprache.json", {"code": code})
        except automatik.FEHLER:
            gespeichert = False
        self.root.title(tr("RoomEQ Guide – Übungsversion"))
        self.hinweis.config(text=tr("Stille Übung ohne Messung · Unabhängig von Room EQ Wizard (REW)"))
        self.titel.config(text=tr("RoomEQ Guide – Übungsversion"))
        self.stopp.config(text=tr("Zu laut · Stopp"))
        if self.a:
            self.zeigen(meldung(self.a) or tr("Aufbau vor jedem Schritt prüfen. Die Probe bleibt stumm."))
            self.anzeigen()
        elif self.startseite:
            self.beginn()
        elif self.vorlagen:
            self.auswahl.anzeigen()
        elif self.optionen:
            self.auswahl.erweitert()
        else:
            self.einstieg(self.vorlage)
        if not gespeichert:
            self.info.set(tr("Sprache konnte nicht gespeichert werden."))

    def pruefdatei(self):
        if not self.plan.get():
            self.info.set(tr("Zuerst den Plan wählen."))
            return
        name = filedialog.askopenfilename(parent=self.root, title=tr("Prüfdatei wählen"))
        if name:
            self.soll.set("")
            try:
                self.soll.set(uebungscheck.referenz(name, self.plan.get()))
                self.info.set(tr("Prüfdatei gelesen. Beim Öffnen wird der Plan verglichen."))
            except automatik.FEHLER:
                self.info.set(tr("Getrennte Prüfdatei erforderlich."))

    def schliessen(self):
        self.anhalten("ende")
        self.root.destroy()

    def anhalten(self, grund):
        if self.wecker is not None:
            self.root.after_cancel(self.wecker)
            self.wecker = None
        if self.kontrolle is not None:
            self.kontrolle.beenden(grund)
            self.kontrolle = None
        if grund != "ende":
            self.hinweis.config(text=tr("Stille Übung ohne Messung · Unabhängig von Room EQ Wizard (REW)"))

    def anzeigen(self):
        k = self.kontrolle
        if not k:
            return
        if k.aktiv:
            self.hinweis.config(text=tr("Stille Übung · automatische Prüfung läuft"))
        else:
            self.hinweis.config(text=tr("Stille Übung · Prüfung beendet"))
        if k.zustand not in ("bereit", "fertig"):
            self.info.set(k.hinweis())

    def beobachten(self):
        self.wecker = None
        k = self.kontrolle
        if not k or not k.aktiv:
            return
        if self.schreibt:
            self.wecker = self.root.after(uebungscheck.ABSTAND*1000, self.beobachten)
            return
        vorher = k.zustand
        k.pruefen()
        if k.zustand != vorher:
            self.anzeigen()
            if k.zustand == "bereit":
                self.info.set(k.hinweis())
        if k.aktiv:
            self.wecker = self.root.after(uebungscheck.ABSTAND*1000, self.beobachten)

    def starten(self):
        self.anhalten("wechsel")
        self.kontrolle = uebungscheck.Kontrolle(self.a)
        self.anzeigen()
        if self.kontrolle.aktiv:
            self.wecker = self.root.after(uebungscheck.ABSTAND*1000, self.beobachten)

    def beginn(self):
        self.a = None
        self.ort_offen = self.vorlagen = self.optionen = self.automatisch = False
        self.funde, self.fehler = automatik.offen()
        if not self.funde and not self.fehler:
            self.auswahl.anzeigen()
            return
        self.startseite = True
        self.leeren()
        self.zeile(0, tr("Deine Übungen"), True)
        self.aktion(4, tr("Neue Übung"), self.auswahl.anzeigen)
        box = self.reihe(5)
        ttk.Button(box, text=tr("Erweitert"), command=self.auswahl.erweitert).pack(side="left")
        ttk.Button(box, text=tr("Ordner öffnen"), command=self.ordner).pack(side="right")
        if self.funde:
            werte = [f"{zeit}   ·   {pfad.name}" for _, pfad, zeit, _, _ in self.funde]
            self.liste = ttk.Combobox(self.seite, state="readonly", values=werte)
            self.liste.grid(row=1, column=0, sticky="ew", pady=6)
            self.liste.current(0)
            self.weiterknopf = self.aktion(2, "", self.fortsetzen)
            self.liste.bind("<<ComboboxSelected>>", self.vorschau)
            self.vorschau()
            self.weiterknopf.focus_set()
        self.info.set(tr("Gespeicherte Übung ohne Ton fortsetzen."))
        if self.fehler:
            self.info.set(tr("Öffnen fehlgeschlagen · {}. Stand oder Speicherort prüfen. Keine neue Übung angelegt.",
                             ", ".join(self.fehler[:2])))

    def vorschau(self, event=None):
        _, _, _, ref, gesamt = self.funde[self.liste.current()]
        self.weiterknopf.config(text=tr("Weitermachen bei Schritt {} von {}", ref["nr"] + 1, gesamt))

    def fortsetzen(self):
        _, pfad, _, ref, _ = self.funde[self.liste.current()]
        try:
            a = automatik.fortsetzen(pfad, ref)
        except automatik.FEHLER:
            self.beginn()
            self.info.set(tr("Stand geändert oder beschädigt. Bitte neu prüfen. Kein Schritt übernommen."))
            return
        self.plan.set(str(a.datei))
        self.soll.set(a.soll)
        self.oeffnen(a, automatisch=True, neu=False)

    def ordner(self):
        try:
            pfad = self.a.ordner if self.a else automatik.basis()
            if not automatik.ps.lokal(pfad).is_dir():
                raise FileNotFoundError
            os.startfile(str(pfad))
        except automatik.FEHLER:
            self.info.set(tr("Ordner lässt sich nicht öffnen."))

    def fremd(self):
        self.plan.set("")
        self.soll.set("")
        self.einstieg()

    def leeren(self):
        for child in self.seite.winfo_children():
            child.destroy()

    def zeile(self, nr, text, gross=False):
        f = ("Segoe UI", 15, "bold") if gross else ("Segoe UI", 11)
        tk.Label(self.seite, text=text, fg=self.p["text"], bg=self.p["base"], anchor="w",
                 justify="left", font=f, wraplength=int(600*self.scale)).grid(row=nr, column=0, sticky="ew", pady=3)

    def reihe(self, nr):
        box = tk.Frame(self.seite, bg=self.p["base"])
        box.grid(row=nr, column=0, sticky="ew", pady=5)
        return box

    def aktion(self, nr, text, funktion):
        button = tk.Button(self.reihe(nr), text=text, command=funktion, relief="flat", pady=6,
                           bg=self.p["main"], fg=self.p["ink"], activebackground=self.p["button"], activeforeground=self.p["text"], highlightcolor=self.p["focus"], highlightbackground=self.p["base"], highlightthickness=2, font=("Segoe UI", 11, "bold"))
        button.pack(fill="x", expand=True)
        return button

    def ordnerwahl(self, titel):
        return filedialog.askdirectory(parent=self.root, title=titel, mustexist=True)

    def einstieg(self, vorlage=None):
        self.a = None
        self.ort_offen = False
        self.startseite = self.optionen = self.vorlagen = self.automatisch = False
        self.vorlage = vorlage
        self.leeren()
        eigen = vorlage in planwahl.VORLAGEN[:2]
        self.zeile(0, (tr(vorlage) if vorlage else tr("Messplan auswählen")) + tr(" · stille Probe"), True)
        box = self.reihe(1)
        tk.Label(box, textvariable=self.plan, width=42, anchor="w", bg=self.p["field"],
                 fg=self.p["text"], wraplength=int(440*self.scale), justify="left").pack(
                     side="left", expand=True, fill="x")
        if not eigen:
            ttk.Button(box, text=tr("Durchsuchen"), command=self.waehlen).pack(side="right")
        if eigen:
            self.zeile(2, tr("Lokale Prüfsumme des Entwurfs"))
        else:
            ttk.Button(self.reihe(2), text=tr("Prüfdatei wählen"), command=self.pruefdatei).pack(side="left")
        tk.Label(self.seite, textvariable=self.soll, width=68, anchor="w",
                 bg=self.p["field"], fg=self.p["text"], wraplength=int(610*self.scale),
                 justify="left").grid(row=3, column=0, sticky="ew")
        self.zeile(4, tr("Simulierter Signalweg"))
        box = self.reihe(5)
        for name, var in (("Eingang", self.eingang), ("Ausgang", self.ausgang)):
            var.set(tr(name) + " " + var.get()[-1])
            ttk.Combobox(box, textvariable=var, state="readonly", width=20,
                         values=(f"{tr(name)} 1", f"{tr(name)} 2")).pack(side="left", padx=(0, 8))
        ttk.Button(box, text=tr("Abstand prüfen"), command=self.abstand).pack(side="right")
        self.zeile(6, tr("Neu anlegen im gewählten Ordner oder einen vorhandenen Stand öffnen."))
        box = self.reihe(7)
        for neu, text in ((True, tr("Neue Probe")), (False, tr("Fortsetzen"))):
            tk.Button(box, text=text, relief="flat", pady=6, command=lambda flag=neu: self.start(flag),
                      bg=self.p["main"], fg=self.p["ink"], activebackground=self.p["button"], activeforeground=self.p["text"], highlightcolor=self.p["focus"], highlightbackground=self.p["base"], highlightthickness=2, font=("Segoe UI", 11, "bold")).pack(
                          side="left", fill="x", expand=True, padx=2)

        box = self.reihe(8)
        ttk.Button(box, text=tr("Zu den Vorlagen"), command=self.auswahl.anzeigen).pack(side="left")
        if not vorlage:
            ttk.Button(box, text=tr("Geführt fortsetzen"), command=lambda: self.start(False, gefuehrt=True)).pack(
                side="right")
        self.info.set(tr("Nur simulierte Geräte. Kein Ton. Für die Fortsetzung denselben Signalweg wählen."))

    def waehlen(self):
        datei = filedialog.askopenfilename(parent=self.root, filetypes=[(tr("Plan"), "*.json")])
        if datei:
            self.plan.set(datei)
            self.soll.set("")

    def start(self, neu, *, gefuehrt=False):
        sha = self.soll.get().strip().lower()
        if not self.plan.get() or not re.fullmatch("[a-f0-9]{64}", sha):
            self.info.set(tr("Nicht OK · Plan und getrennte Prüfdatei wählen."))
            return
        titel = tr("Übergeordneten Ordner wählen") if neu else tr("Sitzungsordner mit Stand.json wählen")
        pfad = self.ordnerwahl(titel)
        if not pfad:
            return
        ziel = Path(pfad)
        if neu:
            ziel /= "Probe-" + uuid4().hex[:12]
        try:
            if self.vorlage:
                modul = "einzelantworten"
                if messkern.plan_lesen(self.plan.get(), sha)["modul"] != modul:
                    raise ValueError(tr("Falsche Vorlage für diesen Plan."))
            weg = "Eingang " + self.eingang.get()[-1] + " / Ausgang " + self.ausgang.get()[-1]
            self.a = messkern.Sitzung(self.plan.get(), sha, ziel, neu=neu, probeweg=weg)
        except (ValueError, RuntimeError, OSError) as exc:
            self.info.set(tr("Nicht OK · {}", texte.problem(exc)))
            return
        self.oeffnen(self.a, automatisch=False, neu=neu, gefuehrt=gefuehrt)

    def oeffnen(self, a, *, automatisch, neu, gefuehrt=False):
        self.a = a
        self.startseite = self.optionen = self.vorlagen = False
        self.automatisch = automatisch
        self.gefuehrt = bool(automatisch or self.vorlage or gefuehrt)
        self.ort_offen = self.gefuehrt and not neu and bool(self.a.aktuell)
        hinweis = meldung(self.a) or tr("Aufbau vor jedem Schritt prüfen. Die Probe bleibt stumm.")
        if neu and self.vorlage:
            try:
                planwahl.merken(self.vorlage, self.auswahl.e)
            except (OSError, ValueError, RuntimeError):
                hinweis += tr(" Vorlagenauswahl konnte nicht gespeichert werden.")
        self.zeigen(hinweis)
        self.starten()

    def abstand(self):
        import abstand

        try:
            plan = messkern.plan_lesen(self.plan.get(), self.soll.get().strip().lower())
        except (OSError, ValueError, RuntimeError) as exc:
            self.info.set(tr("Nicht prüfbar · Plan und Prüfsumme prüfen. {}", texte.problem(exc)))
            return
        abstand.anzeigen(self.root, plan)

    def mausklick(self, event):
        # A fast second mouse press can hit the new button at the old coordinates.
        jetzt = time.monotonic()
        if self.letzter_klick is not None and jetzt - self.letzter_klick < .5:
            return "break"
        self.letzter_klick = jetzt

    def zeigen(self, info):
        self.inhalt(info)
        for box in self.seite.winfo_children():
            for knopf in box.winfo_children():
                if isinstance(knopf, (tk.Button, ttk.Button)) and knopf.cget("text") not in (
                        tr("Pause"), tr("Abstand prüfen"), tr("Ordner öffnen")):
                    knopf.bind("<ButtonPress-1>", self.mausklick, add="+")
        self.anzeigen()

    def inhalt(self, info):
        self.leeren()
        a = self.a
        s = a.aktuell
        self.info.set(info)
        if self.automatisch:
            ttk.Button(self.reihe(8), text=tr("Ordner öffnen"), command=self.ordner).pack(side="left")
        if not s:
            self.zeile(0, tr("Probe abgeschlossen"), True)
            self.zeile(1, tr("Kein Ton und keine Messfreigabe. Belege im Sitzungsordner."))
            if not self.automatisch:
                self.zeile(2, str(a.ordner))
            ttk.Button(self.reihe(3), text=tr("Zur Auswahl"), command=self.pause).pack()
            return
        weg = a.probeweg.replace("Eingang", tr("Eingang")).replace("Ausgang", tr("Ausgang"))
        self.zeile(0, tr("{}  ·  {} von {}  ·  {}", tr({"einzelantworten":"Einzelantworten", "wohnzimmer":"Wohnzimmer", "smart453":"Smart"}[a.plan["modul"]]), s["nr"], len(a.plan["schritte"]), weg))
        self.zeile(1, f"{s['block']}   /   {s['position']}   ·   {s['id']}", True)
        art = tr("DSP-Zweig") if "rew_ausgang" in s else tr("Kanal")
        self.zeile(2, tr("{} {}   ·   Tür {}", art, texte.wert(s["kanal"] or "ungeklärt"), tr(s["tuer"])))
        self.zeile(3, aufbau(s))
        einzel = a.plan["modul"] == "einzelantworten"
        if einzel:
            self.zeile(4, texte.beschreibung(s["grund"]))
        elif "rew_ausgang" in s:
            self.zeile(4, tr("Ausgang offen. Die Zweigwahl gilt nur für die Übung."))
        else:
            self.zeile(4, "Dynamic EQ " + texte.wert(a.plan["dynamic_eq"]))
        if self.ort_offen:
            self.check = None
            self.zeile(5, tr("Mikrofon für die Übung an {} stellen.", s["position"]))
            self.aktion(6, tr("Mikrofon steht"), self.ort_bestaetigen)
            box = self.reihe(7)
            ttk.Button(box, text=tr("Abstand prüfen"), command=self.abstand).pack(side="left")
            ttk.Button(box, text=tr("Pause"), command=self.pause).pack(side="right")
            return
        if einzel and s["frage"]:
            self.zeile(5, texte.beschreibung(s["frage"]))
            self.check = None
            box = self.reihe(6)
            ttk.Button(box, text=tr("Offen lassen"), command=lambda: self.bestaetigen(a, s["id"], auslassen=True)).pack(side="left")
            ttk.Button(box, text=tr("Pause"), command=self.pause).pack(side="right")
            return
        bed = s["art"] == "bedingt"
        frage = a.plan["bedingungen"][s["bedingung"]] if bed else s["art"].capitalize()
        self.zeile(5, texte.beschreibung(frage) if s["kanal"] else tr("Zuordnung offen. Nur Auslassen möglich."))
        key = s.get("bedingung")
        vorgabe = a.entscheidungen.get(key) if bed else None
        box = self.reihe(6)
        self.check = None
        ttk.Button(box, text=tr("Pause"), command=self.pause).pack(side="right")
        box = self.reihe(7)
        if s["art"] != "pflicht" and vorgabe is not True:
            ttk.Button(box, text=tr("Trifft nicht zu") if bed else tr("Auslassen"),
                       command=lambda: self.bestaetigen(a, s["id"], auslassen=True)).pack(side="right", padx=6)
        if s["kanal"] and vorgabe is not False:
            text = (tr("Trifft zu · ") if bed else "") + tr("Übungsschritt starten")
            tk.Button(box, text=text, relief="flat", pady=6, command=lambda: self.bestaetigen(a, s["id"]),
                      bg=self.p["main"], fg=self.p["ink"], activebackground=self.p["button"], activeforeground=self.p["text"], highlightcolor=self.p["focus"], highlightbackground=self.p["base"], highlightthickness=2,
                      font=("Segoe UI", 11, "bold")).pack(side="left", fill="x", expand=True)

    def ort_bestaetigen(self):
        if self.a and self.ort_offen:
            self.ort_offen = False
            self.zeigen(tr("Standort bestätigt. Jetzt Aufbau und Kanal prüfen."))

    def bestaetigen(self, sitzung, kennung, *, auslassen=False):
        if sitzung is not self.a or not sitzung.aktuell or sitzung.aktuell["id"] != kennung:
            return
        self.weiter(auslassen, bestaetigt=True)

    def weiter(self, auslassen, *, bestaetigt=False):
        if self.schreibt or self.ort_offen or not self.a or not self.a.aktuell:
            return
        k = self.kontrolle
        if not k or not k.pruefen(sofort=True):
            self.anzeigen()
            return
        if not auslassen and not bestaetigt:
            self.info.set(tr("Nicht OK · {}", tr("Aufbau und Kanal zuerst bestätigen.")))
            return
        vorher = self.a.aktuell

        def freigabe():
            # Both publication boundaries still precede the atomic directory rename.
            # Process queued Stop, Pause and Close before the final integrity checks.
            self.root.update()
            if k is not self.kontrolle or not k.aktiv or self.a is not k.a:
                raise RuntimeError(tr("Übung angehalten."))
            k.besitz()

        self.schreibt = True
        try:
            uebernehmen(self.a, bestaetigt, auslassen, freigabe=freigabe)
        except (*automatik.FEHLER, tk.TclError) as exc:
            if k is not self.kontrolle:
                return
            if k.pruefen(sofort=True):
                k.fehlgeschlagen(exc)
                self.info.set(tr("Nicht OK · {}. Schritt erneut prüfen.", texte.problem(exc)))
            self.anzeigen()
            return
        finally:
            self.schreibt = False
        if not k.pruefen(sofort=True, schritt=vorher, auslassen=auslassen):
            self.anzeigen()
            return
        self.anzeigen()
        nachher = self.a.aktuell
        if self.gefuehrt and nachher:
            self.ort_offen = vorher["position"] != nachher["position"]
        info = meldung(self.a) or tr("Schritt gesichert.")
        if nachher:
            info += "  ·  " + tr("Als Nächstes · {} / {}", nachher["position"], nachher["kanal"] or tr("offen"))
        self.zeigen(info)

    def pause(self):
        self.anhalten("pause")
        ordner = self.a.ordner
        if self.automatisch:
            self.beginn()
        else:
            self.einstieg(self.vorlage)
        if not self.fehler:
            self.info.set(tr("Gesicherter Stand in {}", ordner.name))

    def stopp_klick(self):
        self.anhalten("stopp")
        ordner = self.a.ordner if self.a else None
        if self.automatisch or not self.a:
            self.beginn()
        else:
            self.einstieg(self.vorlage)
        self.info.set(tr("Nicht OK · Angehalten. Kein weiterer Schritt übernommen.")
                      + (tr(" Stand in {}", ordner.name) if ordner else ""))


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    args = sys.argv[1:]
    if args and args[0] in ("--en", "--de"):
        texte.sprache = args.pop(0)[2:]
    else:
        texte.sprache = automatik.sprache()
    Fenster(root, *args[:2])
    root.deiconify()
    root.mainloop()
