"""Freiwilliger Hinweis für geplante Orte, ohne Änderung des Plans.

valid_position_m und coverage aus Spatial-Analyzer c4942bad3de9507b5a406be07925f91991d0a366,
spatial_analyzer/spatial_coverage.py. Copyright (c) 2026 Klaus, MIT, siehe SPATIAL-LIZENZ.txt.
"""
from __future__ import annotations

import math
import texte
from texte import tr
import tkinter as tk
from collections.abc import Sequence
from tkinter import ttk
from typing import Any

SPEED_OF_SOUND_M_S = 343.0

STATUS_NICHT_PRUEFBAR = "NICHT_PRUEFBAR"


def valid_position_m(value: Any) -> bool:
    """True, wenn `value` drei endliche Zahlen (x, y, z in m) sind."""
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return False
    return all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))
        for v in value
    )


def coverage(position_ids: Sequence[str], positions: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Ausdehnung und Grenzfrequenz der Positionen `position_ids` (Kanal-Mittelung)."""
    by_id = {p.get("id"): p for p in positions}
    coords = [by_id.get(pid, {}).get("position_m") for pid in position_ids]
    n = len(position_ids)
    if n < 2 or not all(valid_position_m(c) for c in coords):
        return {
            "status": STATUS_NICHT_PRUEFBAR,
            "n_positionen": n,
            "ausdehnung_m": None,
            "f_grenze_hz": None,
            "grund": "weniger als 2 Positionen"
            if n < 2
            else "Koordinaten (position_m) fehlen fuer mindestens eine Position",
        }
    pts = [tuple(float(v) for v in c) for c in coords]  # type: ignore[union-attr]
    d = max(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1 :])
    f_grenze = math.inf if d <= 0 else SPEED_OF_SOUND_M_S / (2.0 * d)
    return {
        "status": "GEPRUEFT",
        "n_positionen": n,
        "ausdehnung_m": d,
        "f_grenze_hz": f_grenze if math.isfinite(f_grenze) else None,
        "grund": None if d > 0 else "alle Positionen identisch",
    }


def gruppen(plan):
    """Pflichtwege je Block und Kanal. Mehrfach belegte Orte nur einmal."""
    ergebnis = {}
    for s in plan["schritte"]:
        if s["art"] == "pflicht" and s["kanal"] and not s.get("frage"):
            orte = ergebnis.setdefault((s["block"], s["kanal"]), [])
            if s["position"] not in orte:
                orte.append(s["position"])
    return ergebnis


def hinweis(orte, text):
    if len(orte) < 2:
        return tr("Nicht prüfbar. Mindestens zwei Orte für diesen Kanal nötig.")
    punkte = {}
    try:
        for zeile in text.splitlines():
            if not zeile.strip():
                continue
            name, *werte = zeile.split()
            if name not in orte or name in punkte:
                return tr("Ort unbekannt oder doppelt. Die vorgegebenen Kennungen einmal verwenden.")
            xyz = [float(x.replace(",", ".")) for x in werte]
            if not valid_position_m(xyz):
                raise ValueError
            punkte[name] = xyz
    except (ValueError, OverflowError):
        return tr("Nicht prüfbar. Pro Ort drei gültige Zahlen eingeben, mit Leerzeichen getrennt.")
    if len(punkte) != len(orte):
        return tr("Nicht prüfbar. Es fehlen Koordinaten für mindestens einen Ort.")
    wert = coverage(orte, [{"id": k, "position_m": v} for k, v in punkte.items()])
    d = wert["ausdehnung_m"]
    f = wert["f_grenze_hz"]
    if d == 0:
        return tr("Alle Orte sind identisch. Keine räumliche Aussage möglich.")
    if f is None or not math.isfinite(d) or f <= 0:
        return tr("Nicht prüfbar. Größenordnung und Einheit der Koordinaten prüfen.")
    meter = f"{d:.4g}".replace(".", ",")
    hz = f"{f:.4g}".replace(".", ",")
    if texte.sprache == "en":
        meter, hz = meter.replace(",", "."), hz.replace(",", ".")
    return tr("Größter Abstand {} m. Unter etwa {} Hz decken die Orte weniger als "
              "eine halbe Wellenlänge ab. Auch darüber bleibt eine raumweite Aussage offen.", meter, hz)


def anzeigen(root, plan):
    auswahl = gruppen(plan)
    from fenster import place

    fenster = tk.Toplevel(root)
    fenster.withdraw()

    def zeigen():
        if root.state() == "withdrawn" or float(root.attributes("-alpha")) == 0:
            return
        fenster.update_idletasks()
        place(fenster, fenster.winfo_reqwidth(), fenster.winfo_reqheight(), 240, 160)
        fenster.deiconify()

    fenster.title(tr("Abstand der geplanten Plätze"))
    fenster.transient(root)
    fenster.columnconfigure(0, weight=1)
    fenster.rowconfigure(0, weight=1)
    fenster.bind("<Escape>", lambda _: fenster.destroy())
    box = ttk.Frame(fenster, padding=12)
    box.grid(sticky="nsew")
    ttk.Label(box, text=tr("Nur geplante Pflichtwege mit bekanntem Kanal. Keine Speicherung."),
              wraplength=480).pack(anchor="w")
    if not auswahl:
        ttk.Label(box, text=tr("Keine zugeordneten Pflichtwege.")).pack(anchor="w")
        ttk.Button(box, text=tr("Schließen"), command=fenster.destroy).pack()
        zeigen()
        return
    keys = list(auswahl)
    select = ttk.Combobox(box, state="readonly", values=[f"{b} · {texte.wert(k)}" for b, k in keys])
    select.current(0)
    select.pack(fill="x", pady=6)
    ttk.Label(box, text=tr("Je Ort x y z in Metern, z. B. P01 0 1,2 0,9. Wechsel leert die Eingabe."),
              wraplength=480).pack(anchor="w")
    eingabe = tk.Text(box, height=8, width=54, wrap="none", undo=False)
    eingabe.pack(fill="both", expand=True, pady=8)
    info = tk.StringVar(fenster)
    ttk.Label(box, textvariable=info, wraplength=440, justify="left").pack(anchor="w", pady=6)

    def wechsel(_=None):
        eingabe.delete("1.0", "end")
        eingabe.insert("1.0", "\n".join(k + "  " for k in auswahl[keys[select.current()]]))
        eingabe.mark_set("insert", "1.end")
        eingabe.see("insert")
        info.set(tr("Eingabe freiwillig. Eine fehlende Angabe hält die Probe nicht auf."))

    def pruefen():
        info.set(hinweis(auswahl[keys[select.current()]], eingabe.get("1.0", "end-1c")))

    select.bind("<<ComboboxSelected>>", wechsel)
    wechsel()
    eingabe.bind("<<Modified>>", lambda _: aktualisieren())

    def aktualisieren():
        if eingabe.edit_modified():
            info.set(tr("Nach Änderungen erneut prüfen."))
            eingabe.edit_modified(False)

    eingabe.edit_modified(False)
    ttk.Button(box, text=tr("Abstand prüfen"), command=pruefen).pack(side="left")
    ttk.Button(box, text=tr("Schließen"), command=fenster.destroy).pack(side="right")
    zeigen()
    if fenster.state() != "withdrawn":
        fenster.grab_set()
        eingabe.focus_set()
