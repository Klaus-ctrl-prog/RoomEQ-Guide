"""Offline plan generator and preview. No audio, REW connection or session writes."""
import argparse
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import messkern
import pausenstand as ps
import texte
from texte import tr


def _pruefen(e):
    if not isinstance(e, dict) or set(e) != {"plaetze", "hauptplatz", "ziel", "tuer", "einzeln", "schaltung"}:
        raise ValueError(tr("Eingabe unvollständig oder unbekannte Felder. Siehe planbeispiel.json."))
    orte = e["plaetze"]
    if (not isinstance(orte, list) or not 1 <= len(orte) <= 99
            or not all(isinstance(x, str) and re.fullmatch(r"P(?!00)[0-9]{2}", x) for x in orte)
            or len(set(orte)) != len(orte) or e["hauptplatz"] not in orte):
        raise ValueError(tr("Plätze P01 bis P99 genau einmal angeben. Der Hauptplatz muss enthalten sein."))
    if e["ziel"] not in ("Einzelantworten", "Einzelantworten mit Kontrolle"):
        raise ValueError(tr("Ziel unbekannt."))
    if e["tuer"] not in ("offen", "geschlossen"):
        raise ValueError(tr("Türstellung fehlt."))
    einzeln, schaltung = e["einzeln"], e["schaltung"]
    if (not isinstance(einzeln, dict) or set(einzeln) not in ({"L", "R"}, {"L", "R", "Sub"})
            or any(v is not None and type(v) is not bool for v in einzeln.values())):
        raise ValueError(tr("L, R und ggf. Sub mit true, false oder null angeben."))
    if not isinstance(schaltung, dict) or set(schaltung) - set(einzeln) - {"Alle"}:
        raise ValueError(tr("Unbekannte Schaltstellung."))
    for aktiv in schaltung.values():
        if aktiv is not None and (not isinstance(aktiv, list)
                                   or not all(isinstance(x, str) and x in einzeln for x in aktiv)
                                   or len(aktiv) != len(set(aktiv))):
            raise ValueError(tr("Je Schaltstellung aktive Lautsprecher genau einmal angeben oder null."))


def entwurf(e):
    """The source is a canonical, single-line snapshot of the supplied settings."""
    _pruefen(e)
    quelle = ps.kodieren(e)
    lautsprecher = [k for k in ("L", "R", "Sub") if k in e["einzeln"]]
    schritte = []
    for ort in e["plaetze"]:
        ziele = lautsprecher.copy()
        if e["ziel"] == "Einzelantworten mit Kontrolle" and ort == e["hauptplatz"]:
            ziele.append("Alle")
        for k in ziele:
            gemeinsam = k == "Alle"
            soll = lautsprecher.copy() if gemeinsam else [k]
            grund = ("Am Hauptplatz das Zusammenspiel aller Lautsprecher prüfen." if gemeinsam
                     else f"Einzelantwort von {k} an {ort} ohne andere Lautsprecher erfassen.")
            ist = e["schaltung"].get(k)
            frage = None
            if not gemeinsam and e["einzeln"][k] is not True:
                frage = f"Wie kann {k} allein spielen?"
            elif ist is None or set(ist) != set(soll):
                frage = f"Welche Schaltung aktiviert genau {' + '.join(soll)}?"
            name = f"{ort}_{k}"
            schritte.append({
                "nr": len(schritte) + 1, "id": f"B1.{name}", "messname": name, "block": "B1",
                "position": ort, "tuer": e["tuer"], "quelle_zeile": 1, "art": "pflicht",
                "kanal": None if frage else k, "aktiv": None if frage else soll,
                "soll": soll.copy(), "grund": grund, "frage": frage,
            })
    return {
        "format": "hifi-messplan/entwurf-2", "modul": "einzelantworten", "revision": 1,
        "quellen": [{"datei": "Eingabe.json", "sha256": ps.summe(quelle)}],
        "verwendung": "nur offline", "freigabe": False, "sperre": "spatial-rew-benutzerweit",
        "tuer": e["tuer"], "eingabe": ps.objekt(quelle), "schritte": schritte,
    }


def vorschau(pfad, soll):
    """Vorschau und stille Probe prüfen exakt denselben Plan."""
    return messkern.plan_lesen(pfad, soll)


def liste(p):
    zeilen = [tr("Entwurf · nur offline · Tür {} · keine Messfreigabe", tr(p["tuer"])), ""]
    for s in p["schritte"]:
        status = tr("OFFEN · ") + texte.beschreibung(s["frage"]) if s["frage"] else tr("Aktiv laut Eingabe · ") + " + ".join(s["aktiv"])
        zeilen.append(f"{s['nr']:>2}. {s['id']} · {texte.beschreibung(s['grund'])} {status}")
    return "\n".join(zeilen) + "\n"


def erstellen(quelle, ziel):
    p = entwurf(ps.objekt(ps.lesen(Path(quelle).absolute())))
    ziel = Path(ziel).absolute()
    if ziel.resolve() != ziel:
        raise ValueError(tr("Neuen Ordner ohne Umleitung wählen."))
    ziel.mkdir()
    plan = ziel / "Plan.json"
    raw = ps.kodieren(p)
    sha = ps.summe(raw)
    ps._neu(ziel / "Eingabe.json", ps.kodieren(p["eingabe"]))
    ps._neu(ziel / "Schritte.txt", liste(p).encode())
    ps._neu(plan, raw)
    vorschau(plan, sha)
    return sha


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Schrittfolge für Einzelantworten entwerfen. Nur offline.")
    parser.add_argument("eingabe", help="JSON wie planbeispiel.json")
    parser.add_argument("ordner", help="Neuer, noch nicht vorhandener Ausgabeordner")
    args = parser.parse_args()
    try:
        wert = erstellen(args.eingabe, args.ordner)
    except (OSError, ValueError, RuntimeError, TypeError, RecursionError) as exc:
        sys.exit(f"Kein bestätigter Entwurf. Zielordner nicht als Ergebnis verwenden. {exc}")
    print("Schritte.txt prüfen. Nur Planung, keine Messung. SHA-256 von Plan.json", wert)
