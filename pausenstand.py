"""User-wide exclusion and a two-phase pointer to immutable offline checkpoints."""

import hashlib
from texte import tr
import json
import os
import tempfile
import time
import lokalpfad
from contextlib import contextmanager
from pathlib import Path

def lokal(pfad):
    try:
        return lokalpfad.lokal(pfad)
    except ValueError as exc:
        raise ValueError(tr("Speicherort umgeleitet.")) from exc


def appdir():
    local = os.environ.get("LOCALAPPDATA")
    return (Path(local) if local else Path.home() / "AppData" / "Local") / "RoomEQ-Guide"


# Keep the original profile and lock name so both versions exclude concurrent writes.
SPERRE = appdir() / "RoomEQ-Guide.lock"


@contextmanager
def sperre(pfad=None):
    pfad = SPERRE if pfad is None else pfad
    lokal(pfad).parent.mkdir(parents=True, exist_ok=True)
    if pfad.resolve() != pfad or pfad.is_symlink():
        raise RuntimeError(tr("Sperrdatei ist umgeleitet."))
    with pfad.open("a+b") as datei:
        datei.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(datei.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(datei, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(tr("Andere Sitzung aktiv oder Sperre nicht verfügbar.")) from exc
        def pruefe():
            if (datei.closed or pfad.resolve() != pfad
                    or not os.path.samestat(os.fstat(datei.fileno()), pfad.stat())):
                raise RuntimeError(tr("Schreibsperre verloren."))

        pruefe()
        yield pruefe
        pruefe()


def summe(daten):
    return hashlib.sha256(daten).hexdigest()


def kodieren(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()


def _objekt(paare):
    if len(dict(paare)) != len(paare):
        raise ValueError(tr("Doppelter Schlüssel."))
    return dict(paare)


def objekt(raw):
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_objekt)
    if not isinstance(doc, dict):
        raise TypeError(tr("JSON-Objekt erwartet."))
    kodieren(doc)  # reject non-finite numbers, including exponent overflow
    return doc


def lesen(pfad):
    if lokal(pfad).is_symlink() or pfad.resolve() != pfad or not pfad.is_file():
        raise ValueError(tr("{} fehlt oder ist verknüpft.", pfad.name))
    if pfad.stat().st_nlink != 1:
        raise ValueError(tr("{} ist mehrfach verknüpft.", pfad.name))
    return pfad.read_bytes()


def _neu(pfad, daten):
    with pfad.open("xb") as f:
        f.write(daten)
        f.flush()
        os.fsync(f.fileno())
    if lesen(pfad) != daten:
        raise OSError(tr("Rücklesen von {} fehlgeschlagen.", pfad.name))


def _marke(ziel, alt, offen=None, kontrollieren=None):
    # A short-lived reader may prevent Windows replacing the pointer even
    # after the new checkpoint directory has already been committed.
    vorher = (lokal(ziel).stat(), lesen(ziel)) if os.path.lexists(ziel) else None
    payload = kodieren({"aktuell": alt, "ausstehend": offen})
    with tempfile.NamedTemporaryFile(dir=ziel.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            raw = kodieren({"stand": json.loads(payload), "sha256": summe(payload)})
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
            geschrieben = os.fstat(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    def eigener_entwurf():
        return os.path.samestat(geschrieben, lokal(tmp).stat()) and lesen(tmp) == raw

    try:
        try:
            os.replace(tmp, ziel)
        except PermissionError as exc:
            if (getattr(exc, "winerror", None) not in (5, 32, 33)
                    or vorher is None or kontrollieren is None):
                raise
            time.sleep(0.05)
            kontrollieren()
            if (lesen(ziel) != vorher[1] or not os.path.samestat(vorher[0], ziel.stat())
                    or not eigener_entwurf()):
                raise
            # Retry only this rename, never replay a step or publish the directory twice.
            os.replace(tmp, ziel)
    except BaseException:
        if os.path.lexists(tmp) and eigener_entwurf():
            tmp.unlink()
        raise


def _konflikt(basis, fehler, dokument):
    try:
        ordner = Path(tempfile.mkdtemp(dir=basis, prefix="Konflikt-"))
        for original in {dokument, basis / "Stand.json"}:
            if lokal(original).is_file() and not original.is_symlink() and original.resolve() == original:
                _neu(ordner / original.name, original.read_bytes())
        hinweis = tr("Kopie unter {}.", ordner)
    except (ValueError, OSError) as exc:
        hinweis = tr("Kopie unvollständig ({}). Ordner separat sichern.", exc)
    raise RuntimeError(tr("Stopp. {} {} Keine Fortsetzung.", fehler, hinweis)) from fehler


def _fehler(exc):
    raise exc


def _ordner(basis, nr):
    if type(nr) is not int or not 0 <= nr <= 9999:
        raise ValueError(tr("Ungültige Schrittnummer."))
    return basis / f"Stand-{nr:04d}"


def pruefen(basis, *, kopie=True):
    """Check the latest complete snapshot, including the finished blocks it references."""
    dokument = basis / "Stand.json"
    lokal(basis / "Stand-0000" / "Plan.json")
    if (basis.resolve() != basis or not lokal(dokument).is_file()
            or not (basis / "Stand-0000" / "Plan.json").is_file()):
        raise RuntimeError(tr("Keine vollständige Sitzung. Ordner und gesicherten Plan prüfen."))
    try:
        marke = objekt(lesen(dokument))
        stand = marke["stand"]
        if summe(kodieren(stand)) != marke["sha256"]:
            raise ValueError(tr("Prüfsumme des Stands weicht ab."))
        aktuell, offen = stand["aktuell"], stand["ausstehend"]
        if offen and os.path.lexists(lokal(_ordner(basis, offen["nr"]))):
            aktuell = offen
        if not aktuell:
            raise ValueError(tr("Erster Stand unvollständig. Neuen Ordner wählen."))
        nr = aktuell["nr"]
        ziel = lokal(_ordner(basis, nr))
        if {p.name for p in basis.glob("Stand-*")} != {
            _ordner(basis, i).name for i in range(nr + 1)
        }:
            raise ValueError(tr("Reihenfolge der gespeicherten Stände stimmt nicht."))
        todo = [aktuell]
        gesehen = set()
        while todo:
            ref = todo.pop()
            i = ref["nr"]
            if i in gesehen or i > nr:
                raise ValueError(tr("Fehlerhafter Blockverweis."))
            gesehen.add(i)
            pfad = _ordner(basis, i)
            dokument = pfad / ("Abschluss.json" if ref["fertig"] else "Pause.json")
            beleg = lesen(dokument)
            if summe(beleg) != ref["sha256"]:
                raise ValueError(tr("Pausenbeleg passt nicht zum Stand."))
            daten = objekt(beleg)
            if daten["nr"] != i or daten["lauf"] != aktuell["lauf"]:
                raise ValueError(tr("Fremder Pausenbeleg."))
            if i == nr:
                letzter = daten
                todo.extend(daten["bloecke"])
            erwartet = {dokument}
            if not isinstance(daten["dateien"], dict):
                raise TypeError(tr("Dateiliste fehlt."))
            for name, sha in daten["dateien"].items():
                if (Path(name).anchor or ".." in Path(name).parts
                        or not lokal(pfad / name).resolve().is_relative_to(pfad)):
                    raise ValueError(tr("Ungültiger Verweis."))
                dokument = pfad / name
                if summe(lesen(dokument)) != sha:
                    raise ValueError(tr("Geänderte Datei {}.", dokument.name))
                erwartet.add(dokument)
                if dokument.parent != pfad:
                    erwartet.add(dokument.parent)
            gefunden = set()
            for top, dirs, files in os.walk(pfad, onerror=_fehler):
                for n in dirs + files:
                    gefunden.add(lokal(Path(top) / n))
            if gefunden != erwartet:
                raise ValueError(tr("Unerwartete Datei im gespeicherten Stand."))
        return aktuell, letzter, ziel
    except (KeyError, IndexError, TypeError, ValueError, RecursionError) as exc:
        if not kopie:
            raise
        _konflikt(basis, exc, dokument)


def speichern(basis, alt, daten, dateien, fertig, vor_freigabe, besitz):
    """The directory rename publishes the complete set. Old snapshots stay untouched."""
    lokal(basis / "Stand.json")
    staging = Path(tempfile.mkdtemp(prefix="Entwurf-", dir=basis))
    for name, raw in dateien.items():
        datei = staging / name
        datei.parent.mkdir(exist_ok=True)
        _neu(datei, raw)
    beleg = kodieren({**daten, "dateien": {k: summe(v) for k, v in dateien.items()}})
    _neu(staging / ("Abschluss.json" if fertig else "Pause.json"), beleg)
    neu = {"nr": daten["nr"], "lauf": daten["lauf"], "sha256": summe(beleg), "fertig": fertig}
    ziel = _ordner(basis, neu["nr"])
    vor_freigabe()
    if os.path.lexists(ziel):
        raise RuntimeError(tr("Ziel des neuen Stands bereits belegt."))
    _marke(basis / "Stand.json", alt, neu, vor_freigabe)
    vor_freigabe()
    os.replace(staging, ziel)

    def bestaetigen():
        besitz()
        if pruefen(basis)[0] != neu:
            raise RuntimeError(tr("Gespeicherter Stand nicht bestätigt."))

    bestaetigen()
    _marke(basis / "Stand.json", neu, None, bestaetigen)
    return neu
