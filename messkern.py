"""Plan-bound offline exercise. Never records, plays or sends a command to REW."""

import os
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pausenstand as ps
import texte
from texte import tr


def _zeit():
    return datetime.now(UTC).isoformat()


def _positiv(n):
    return type(n) is int and n > 0


def _kennung(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,70}", name):
        raise ValueError(tr("Ungültiger Name im Plan."))
    if re.fullmatch("CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", name.upper()):
        raise ValueError(tr("Reservierter Name im Plan."))
    return name


def _plan(raw, soll):
    if ps.summe(raw) != soll:
        raise RuntimeError(tr("Plan geändert. Prüfsumme und Freigabestand prüfen."))
    try:
        if b"\r" in raw:
            raise ValueError(tr("Plan muss UTF-8 mit LF verwenden."))
        p = ps.objekt(raw)
        if (p["format"] != "hifi-messplan/entwurf-2" or p["freigabe"] is not False
                or p["verwendung"] != "nur offline" or p["sperre"] != "spatial-rew-benutzerweit"):
            raise ValueError(tr("Nur ein gesperrter Offlineplan ist zulässig."))
        if p["modul"] == "einzelantworten":
            # Mit der Planung aus derselben Eingabe vergleichen. Auch Typen zählen.
            from planersteller import entwurf

            if ps.kodieren(p) != ps.kodieren(entwurf(p["eingabe"])):
                raise ValueError(tr("Plan und Planungsangaben widersprechen sich."))
            return p
        if (p["modul"] not in ("wohnzimmer", "smart453") or not _positiv(p["revision"])
                or not isinstance(p["quellen"], list) or not p["quellen"]):
            raise ValueError(tr("Modul, Revision oder Quellennachweis fehlt."))
        for q in p["quellen"]:
            if (not isinstance(q["datei"], str) or not q["datei"].strip()
                    or not re.fullmatch("[a-f0-9]{64}", q["sha256"])):
                raise ValueError(tr("Ungültiger Quellennachweis."))
        if p["modul"] == "wohnzimmer" and p["dynamic_eq"] not in ("entfällt", "aus"):
            raise ValueError(tr("Dynamic EQ ungeklärt."))
        if not isinstance(p["schritte"], list) or not 0 < len(p["schritte"]) <= 9999:
            raise ValueError(tr("Ungültiger Planumfang."))
        ids, namen, bloecke = set(), set(), []
        for nr, s in enumerate(p["schritte"], 1):
            block = _kennung(s["block"])
            if not bloecke or block != bloecke[-1]:
                if block in bloecke:
                    raise ValueError(tr("Blockfolge unterbrochen."))
                bloecke.append(block)
            if (not _positiv(s["quelle_zeile"]) or type(s["nr"]) is not int or s["nr"] != nr or not isinstance(s["id"], str)
                    or not s["id"].strip() or s["id"] in ids
                    or s["art"] not in ("pflicht", "bedingt", "optional")):
                raise ValueError(tr("Schrittfolge, Kennung oder Art ungültig."))
            ids.add(s["id"])
            if p["tuer"] not in ("geschlossen", "offen") or s["tuer"] != p["tuer"]:
                raise ValueError(tr("Türvorgabe fehlt oder ist widersprüchlich."))
            pos = _kennung(s["position"])
            kanal = s["kanal"]
            if kanal is not None and (not isinstance(kanal, str) or not kanal.strip()):
                raise ValueError(tr("Ungültiger Kanal."))
            name = _kennung(s.get("messname", s["id"]))
            if (block.lower(), name.lower()) in namen:
                raise ValueError(tr("Doppelter Messname."))
            namen.add((block.lower(), name.lower()))
            if s["art"] == "bedingt" and not (isinstance(s["bedingung"], str)
                    and s["bedingung"] and p["bedingungen"][s["bedingung"]]):
                raise ValueError(tr("Bedingung ungeklärt."))
            if p["modul"] == "smart453":
                for feld in ("fenster", "heckklappe"):
                    if p[feld] not in ("offen", "geschlossen") or s[feld] != p[feld]:
                        raise ValueError(tr("Fenster oder Heckklappe widerspricht dem Plan."))
                if ("rew_ausgang" not in s or s["rew_ausgang"] is not None
                        or s["verdeck"] not in ("offen", "geschlossen")
                        or (kanal is None and not s["frage"])):
                    raise ValueError(tr("DSP-Zweig, REW-Ausgang oder Verdeck ungeklärt."))
            else:
                if ("rew_ausgang" in s or kanal not in ("L", "R", "LR")
                        or not re.fullmatch(r"B[1-4]", block)):
                    raise ValueError(tr("Kanal oder Block nicht darstellbar."))
                state = s["zustand"]
                erwartet = f"{pos}_{kanal}" if state == "2.0" else f"ABA_{state}_{kanal}_{pos}"
                if (state not in ("2.0", "A1", "B", "A2") or name != erwartet
                        or s["saxx"] != {"2.0": "aus", "B": "aktiv"}.get(state, "stumm")
                        or s["id"] != f"{block}.{name}" or s["stopfen"] not in ("drin", "entfernt")):
                    raise ValueError(tr("Messname oder Zustand widerspricht dem Plan."))
        return p
    except (KeyError, TypeError, RecursionError) as exc:
        raise ValueError(tr("Plan unvollständig oder unlesbar.")) from exc


def plan_lesen(pfad, soll):
    return _plan(ps.lesen(Path(pfad).absolute()), soll)


def _eintrag(plan, s, ausgelassen):
    name = s.get("messname", s["id"])
    status = "skipped" if ausgelassen else "completed"
    if plan["modul"] == "einzelantworten" and s["frage"]:
        status = "open"
    notiz = (
        f"Messung: {name}\nNur stille Probe. Keine Messung oder Freigabe.\n"
        f"Position: {s['position']}\nKanal laut Plan: {s['kanal'] or 'offen'}\n"
        f"Tür laut Plan: {s['tuer']}\nDynamic EQ: {plan.get('dynamic_eq', 'offen')}\n"
        f"Schritt: {ps.kodieren(s).decode()}"
    )
    return {"measurement_name": name, "position_id": s["position"], "channel": s.get("rew_ausgang", s["kanal"]),
                "aba_state": None if s.get("zustand") == "2.0" else s.get("zustand"),
                "timestamp": _zeit(), "notes_text": notiz, "status": status,
                "uuid": None, "detection_status": None, "qc_findings": [], "metadata_findings": [],
                "kef_snapshot": None, "smart453_preset": None, "rew_write": None, "audio": None}


def _dateien(p, lauf, s, eintraege):
    """One read-only dry-run manifest per block. Never assert a measured operating state."""
    block = s["block"]
    datei = block + "_manifest.json"
    wohnraum = p["modul"] == "wohnzimmer"
    run_id = lauf + "-" + block
    doc = {"manifest_version": 2, "run_id": run_id, "profile": p["modul"], "dry_run": True,
               "created_at": eintraege[0]["timestamp"], "block": int(block[1:]) if wohnraum else None,
               "use_aba": wohnraum and s["zustand"] != "2.0",
               "port_state": {"drin": "stopfen_ein", "entfernt": "offen"}.get(s.get("stopfen")),
               "signal_path": None, "operating_state": None, "integrity_required": True, "entries": eintraege,
               "setup_notes": "Offlineprobe ohne Gerät. Tür und Dynamic EQ nur laut Plan.",
               "timing_qc": {"status": "INCONCLUSIVE", "reason": "Keine Zeitbasis in der Probe."},
               "resume_events": [], "predecessor": None, "nachtraege": []}
    raw = ps.kodieren(doc)
    beleg = {"run_id": run_id, "manifest_name": datei, "n_entries": len(eintraege),
                 "sha256": ps.summe(raw), "written_at": _zeit()}
    dateien = {datei: raw, datei + ".integritaet": ps.kodieren(beleg)}
    for e in eintraege:
        dateien[f"notes_{block}/{_kennung(e['measurement_name'])}.txt"] = e["notes_text"].encode()
    return dateien


def _speicherfehler(exc):
    grund = tr("Speicherplatz fehlt") if exc.errno == 28 else tr("Datei gesperrt oder nicht verfügbar")
    return RuntimeError(tr("Stopp. {}. Ordner sichern und Stand vor dem Fortsetzen prüfen. {}", grund, texte.problem(exc)))


class Sitzung:
    """A step is acknowledged only after the checkpoint can be read back under the lock."""

    def __init__(self, datei, soll, ordner, *, neu=False, probeweg=None):
        if probeweg is not None and (not isinstance(probeweg, str) or not probeweg.strip()):
            raise ValueError(tr("Probeweg fehlt."))
        self.probeweg = probeweg
        self.datei, self.soll = Path(datei).absolute(), soll
        self.ordner = Path(ordner).absolute()
        ps.lokal(self.ordner)
        if self.ordner.resolve() != self.ordner or self.ordner.is_symlink():
            raise RuntimeError(tr("Sitzungsordner ist umgeleitet."))
        try:
            with ps.sperre() as pruefe:
                raw = ps.lesen(self.datei)
                self.plan = _plan(raw, soll)
                if neu:
                    if os.path.lexists(self.ordner):
                        raise RuntimeError(tr("Ordner bereits belegt. Fortsetzen oder neuen Ordner wählen."))
                    self.ordner.mkdir(parents=True)
                    start = {"nr": 0, "lauf": uuid4().hex, "plan": soll, "bloecke": [], "urteil": None,
                                 "letzter": None, "naechster": self.plan["schritte"][0]["id"]}
                    start.update(versuch=1, entscheidungen={}, probeweg=self.probeweg)
                    ps.speichern(self.ordner, None, start, {"Plan.json": raw}, False,
                                 lambda: (pruefe(), self._plan_pruefen()), pruefe)
                self._laden()
        except OSError as exc:
            raise _speicherfehler(exc) from exc

    def _laden(self):
        self._ref, d, self.stand = ps.pruefen(self.ordner)
        if d["plan"] != self.soll:
            raise RuntimeError(tr("Plan und Sitzung passen nicht zusammen."))
        if ps.summe(ps.lesen(self.ordner / "Stand-0000" / "Plan.json")) != self.soll:
            raise RuntimeError(tr("Gesicherter Plan geändert. Keine Fortsetzung."))
        if d.get("probeweg") != self.probeweg:
            raise RuntimeError(tr("Anderer Probeweg. Die bisherige Auswahl wiederherstellen."))
        self.anzahl = d["nr"]
        self.entscheidungen = d["entscheidungen"]
        if (d["versuch"] != 1 or not isinstance(self.entscheidungen, dict)
                or self.anzahl > len(self.plan["schritte"])
                or d["letzter"] != (self.plan["schritte"][self.anzahl - 1]["id"] if self.anzahl else None)):
            raise RuntimeError(tr("Pausenbeleg unvollständig oder widersprüchlich."))
        self.urteil = d["urteil"]
        self.bloecke = d["bloecke"]
        self.lauf = d["lauf"]
        s = self.aktuell
        if d["naechster"] != (s["id"] if s else None):
            raise RuntimeError(tr("Nächster Schritt widerspricht dem Plan."))

    @property
    def aktuell(self):
        schritte = self.plan["schritte"]
        return schritte[self.anzahl].copy() if self.anzahl < len(schritte) else None

    def _plan_pruefen(self):
        if plan_lesen(self.datei, self.soll) != self.plan:
            raise RuntimeError(tr("Plan während der Sitzung verändert."))

    def _stand_pruefen(self, *, kopie=True):
        self._plan_pruefen()
        ref, d, pfad = ps.pruefen(self.ordner, kopie=kopie)
        if ps.summe(ps.lesen(self.ordner / "Stand-0000" / "Plan.json")) != self.soll:
            raise RuntimeError(tr("Gesicherter Plan geändert. Keine Fortsetzung."))
        if (ref != self._ref or pfad != self.stand or d["lauf"] != self.lauf
                or d["plan"] != self.soll or d["nr"] != self.anzahl
                or d.get("probeweg") != self.probeweg
                or d["entscheidungen"] != self.entscheidungen or d["bloecke"] != self.bloecke):
            raise RuntimeError(tr("Stand hat sich geändert. Bitte neu öffnen."))

    def weiter(self, schritt, kanal, tuer, *, auslassen=False, zu_laut=False, bedingt=None, freigabe=None):
        try:
            with ps.sperre() as pruefe:
                self._stand_pruefen()
                s = self.aktuell
                if not s or (schritt, kanal, tuer) != (s["id"], s["kanal"], s["tuer"]):
                    raise RuntimeError(tr("Nicht OK. Schritt, Kanal oder Tür passt nicht."))
                if type(auslassen) is not bool or type(zu_laut) is not bool:
                    raise ValueError(tr("Eindeutige Entscheidung erforderlich."))
                if zu_laut:
                    raise RuntimeError(tr("Nicht OK. Zu laut. Schritt nicht übernommen."))
                offen = self.plan["modul"] == "einzelantworten" and bool(s["frage"])
                if offen and not auslassen:
                    raise RuntimeError(tr("Nicht OK. Frage offen. Nur offen lassen möglich."))
                if auslassen and s["art"] == "pflicht" and not offen:
                    raise RuntimeError(tr("Nicht OK. Pflichtschritt darf nicht entfallen."))
                if not auslassen and not kanal:
                    raise RuntimeError(tr("Nicht OK. Kanal offen. Keine Zuordnung erfinden."))
                entscheidungen = self.entscheidungen.copy()
                if s["art"] == "bedingt":
                    key = s["bedingung"]
                    if (type(bedingt) is not bool or bedingt == auslassen
                            or entscheidungen.setdefault(key, bedingt) != bedingt):
                        raise RuntimeError(tr("Bedingung offen oder bereits anders entschieden."))
                elif bedingt is not None:
                    raise RuntimeError(tr("Keine Bedingung für diesen Schritt."))
                def pruefung():
                    if freigabe is not None:
                        freigabe()
                    pruefe()

                ref = self._schreiben(s, auslassen, entscheidungen, pruefung, pruefe)
                self._laden()
                if self._ref != ref:
                    raise RuntimeError(tr("Neuer Stand nicht bestätigt."))
        except OSError as exc:
            raise _speicherfehler(exc) from exc

    def _schreiben(self, s, auslassen, entscheidungen, pruefe, besitz):
        nr = self.anzahl + 1
        plan = self.plan["schritte"]
        block = s["block"]
        bloecke = self.bloecke.copy()
        eintraege = []
        if self.anzahl:
            if plan[self.anzahl - 1]["block"] == block:
                doc = ps.objekt(ps.lesen(self.stand / (block + "_manifest.json")))
                eintraege = doc["entries"]
            else:
                bloecke.append(self._ref)
        eintraege.append(_eintrag(self.plan, s, auslassen))
        fertig = nr == len(plan)
        urteil = None
        if fertig or (plan[nr]["block"], plan[nr]["position"]) != (block, s["position"]):
            offen = any(e["status"] in ("skipped", "open") for e in eintraege if e["position_id"] == s["position"])
            urteil = "Empfehlung" if offen or self.plan["modul"] == "smart453" else "OK"
        d = {"nr": nr, "lauf": self.lauf, "plan": self.soll, "bloecke": bloecke, "urteil": urteil,
                 "versuch": 1, "entscheidungen": entscheidungen, "probeweg": self.probeweg,
                 "letzter": s["id"], "naechster": None if fertig else plan[nr]["id"]}
        dateien = _dateien(self.plan, self.lauf, s, eintraege)
        return ps.speichern(self.ordner, self._ref, d, dateien, fertig,
                            lambda: (pruefe(), self._stand_pruefen()), besitz)
