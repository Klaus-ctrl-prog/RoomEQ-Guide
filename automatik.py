"""Only practices created in our own local directory are offered automatically."""
import datetime
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4

import messkern
import pausenstand as ps
from texte import tr


def windows_sprache():
    if os.name == "nt":
        import ctypes
        # German primary language, including Switzerland and Austria.
        if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 7:
            return "de"
    return "en"


def lesen(name):
    pfad = ps.lokal(ps.appdir() / name)
    if not pfad.exists():
        return None
    if pfad.stat().st_size > 512:
        raise ValueError(tr("Gespeicherte Auswahl prüfen."))
    return ps.objekt(ps.lesen(pfad))


def merken(name, wert):
    pfad = ps.lokal(ps.appdir() / name)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=pfad.parent, delete=False) as f:
        f.write(ps.kodieren(wert))
    try:
        os.replace(f.name, ps.lokal(pfad))
    finally:
        Path(f.name).unlink(missing_ok=True)


def sprache():
    try:
        data = lesen("Sprache.json")
        if data and data.get("code") in ("de", "en"):
            return data["code"]
    except (ValueError, OSError, TypeError, RuntimeError, RecursionError):
        pass
    return windows_sprache()


def basis():
    return ps.lokal(ps.appdir() / "Uebungen")


def anlegen(datei, sha):
    ordner = basis() / ("Probe-" + uuid4().hex[:12])
    return messkern.Sitzung(datei, sha, ps.lokal(ordner), neu=True,
                            probeweg="Eingang 1 / Ausgang 1")


def _stand(ordner):
    # Only inspect a direct child of Uebungen. Never trust a path from a JSON file.
    if (ordner.parent != basis() or not re.fullmatch(r"Probe-[a-f0-9]{12}", ordner.name)
            or not ps.lokal(ordner).is_dir()):
        raise RuntimeError(tr("Speicherort umgeleitet."))
    ref, d, _ = ps.pruefen(ordner, kopie=False)
    start = ordner / "Stand-0000"
    erste = ps.objekt(ps.lesen(start / "Pause.json"))
    datei = start / "Plan.json"
    soll, weg = d["plan"], d["probeweg"]
    if (any(erste[key] != d[key] for key in ("lauf", "plan", "probeweg"))
            or erste["nr"] != 0 or erste["dateien"] != {"Plan.json": soll}
            or not isinstance(weg, str) or not re.fullmatch("Eingang [12] / Ausgang [12]", weg)):
        raise RuntimeError(tr("Plan und Sitzung passen nicht zusammen."))
    plan = messkern.plan_lesen(datei, soll)
    nr = d["nr"]
    schritte = plan["schritte"]
    if (plan["modul"] != "einzelantworten" or type(nr) is not int or
            not 0 <= nr <= len(schritte) or ref["fertig"] is not (nr == len(schritte)) or
            d["naechster"] != (schritte[nr]["id"] if nr < len(schritte) else None) or
            d["letzter"] != (schritte[nr-1]["id"] if nr else None)):
        raise RuntimeError(tr("Nächster Schritt widerspricht dem Plan."))
    return datei, soll, weg, ref, len(schritte)


FEHLER = (ValueError, TypeError, RecursionError, KeyError, IndexError,
          RuntimeError, OSError, OverflowError, AttributeError)


def offen():
    funde, fehler = [], []
    try:
        root = basis()
        if not root.exists():
            return [], []
        for ordner in root.iterdir():
            if not ordner.name.startswith("Probe-"):
                continue
            try:
                _, _, _, ref, gesamt = _stand(ordner)
                if not ref["fertig"]:
                    zeit = (ordner / "Stand.json").stat().st_mtime_ns
                    datum = datetime.datetime.fromtimestamp(zeit / 1e9).strftime("%Y-%m-%d %H:%M")
                    funde.append((zeit, ordner, datum, ref, gesamt))
            except FEHLER:
                fehler.append(ordner.name)
    except FEHLER:
        fehler.append("Uebungen")
    return sorted(funde, reverse=True), fehler


def fortsetzen(ordner, angezeigt):
    datei, soll, weg, ref, _ = _stand(ordner)
    if ref != angezeigt or ref["fertig"]:
        raise RuntimeError(tr("Stand hat sich geändert. Bitte neu öffnen."))
    # Recheck the snapshot inside the normal user-wide lock, including a race
    # between reading the preview and opening the session.
    a = messkern.Sitzung(datei, soll, ordner, probeweg=weg)
    if a._ref != ref or not a.aktuell:
        raise RuntimeError(tr("Stand hat sich geändert. Bitte neu öffnen."))
    return a
