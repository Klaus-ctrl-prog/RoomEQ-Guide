"""Create an offline exercise folder with a local, pip-free Python environment."""
import argparse
from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4
import os
import tempfile
import hashlib
import json
import subprocess
import sys
try:
    import venv
except ImportError:
    sys.exit("venv fehlt. Vollständiges Python installieren. / Install Python including venv.")
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from lokalpfad import lokal


DATEIEN = (
    "uebungscheck.py", "tests/test_uebungscheck.py",
    "fenster.py", "prueffenster.py", "tests/test_fenster.py",
    "automatik.py", "lokalpfad.py", "tests/test_automatik.py", "planpaket.py", "tests/test_setup.py",
    "farben.py", "tkfarben.py", "tests/test_farben.py", "tests/test_profil.py", "texte.py", "tests/test_sprache.py", "abstand.py", "tests/test_abstand.py", "SPATIAL-LIZENZ.txt", "LICENSE", "ERSTER-START.txt", "README.md", "README.en.md",
    "planprobe.py", "messkern.py", "pausenstand.py", "RoomEQ-Plan.cmd", "ANLEITUNG.md",
    "tests/test_messkern.py", "tests/test_planprobe.py",
    "planersteller.py", "planbeispiel.json", "tests/test_planersteller.py",
    "planwahl.py", "tests/test_planwahl.py", "CHANGELOG.md", "QUELLEN.md", "QUICKSTART.md",
    "FEEDBACK.md", "bilder_test.py",
    *(f"images/{lang}-{state}.png" for lang in ("de", "en")
      for state in ("plan", "step", "position", "resume")),
)


def standard():
    """Keep the existing data root, with a separate program folder for this release."""
    local = os.environ.get("LOCALAPPDATA")
    return lokal((Path(local) if local else Path.home() / "AppData" / "Local")
                 / "RoomEQ-Guide" / "Programm-0.3.0")


def python(ziel):
    return lokal(ziel / ".venv" / "Scripts" / "python.exe")


def katalog(quelle):
    return {name: hashlib.sha256(lokal(quelle / name).read_bytes()).hexdigest()
            for name in DATEIEN}


def nachweis(ziel, hashes):
    return {**hashes, **{name: hashlib.sha256(lokal(ziel / name).read_bytes()).hexdigest()
                         for name in (".venv/Scripts/python.exe", ".venv/pyvenv.cfg")}}


@contextmanager
def sperre(ziel):
    pfad = lokal(ziel.parent / ("." + ziel.name + ".setup.lock"))
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("a+b") as f:
        f.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(f"Einrichtung läuft oder gesperrt. Bitte warten und erneut öffnen.\n"
                               f"Setup busy. Please wait and try again.\n{ziel}") from exc
        yield


def startmarke(ziel):
    return {"programm": "RoomEQ Plan", "version": "0.3.0",
            "phase": "Einrichtung", "ziel": str(ziel)}


def schreiben(pfad, daten):
    # Publish only a complete marker. On Windows rename refuses to replace a file.
    tmp = lokal(pfad.with_name("Teil-" + uuid4().hex + ".json"))
    with tmp.open("x", encoding="utf8", newline="\n") as f:
        json.dump(daten, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    tmp.rename(lokal(pfad))


def stopp(ziel):
    return ValueError(f"Ordner unvollständig oder geändert. Nichts überschrieben.\n{ziel}\n"
                      "Diesen Programmordner prüfen und separat sichern. Dann nur diesen "
                      "Ordner umbenennen und Einrichten.cmd erneut öffnen. Uebungen unverändert lassen.\n"
                      "Incomplete or changed folder. Nothing overwritten. Check and back up the "
                      "program folder above. Rename only that folder, then open Einrichten.cmd "
                      "again. Leave Uebungen untouched.")


def einrichten(ziel):
    ziel = lokal(Path(ziel).absolute())
    daten = standard().parent / "Uebungen"
    if ziel.is_relative_to(daten) or daten.is_relative_to(ziel):
        raise ValueError(f"Übungsordner geschützt. Einrichten.cmd ohne Ziel öffnen.\n"
                         f"Protected practice directory. Run Einrichten.cmd without a destination.\n{ziel}")
    quelle = lokal(Path(__file__).absolute().parent)
    hashes = katalog(quelle)
    with sperre(ziel):
        return _einrichten(ziel, quelle, hashes)


def _einrichten(ziel, quelle, hashes):
    lokal(ziel)
    fertig = ziel / "Fertig.json"
    start = ziel / "Start.json"
    if ziel.exists() and (not ziel.is_dir() or any(ziel.iterdir())):
        try:
            if os.path.lexists(fertig):
                if (lokal(fertig).is_file() and katalog(ziel) == hashes and
                        json.loads(fertig.read_text("utf8")) == nachweis(ziel, hashes)):
                    return False
                raise stopp(ziel)
            if (ziel == quelle or quelle.is_relative_to(ziel) or
                    not lokal(start).is_file() or
                    json.loads(start.read_text("utf8")) != startmarke(ziel) or
                    os.path.lexists(ziel / "Uebungen")):
                raise stopp(ziel)
        except (ValueError, OSError, RecursionError) as exc:
            raise stopp(ziel) from exc
        # Keep every byte, including any files left by an interrupted test.
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = lokal(ziel.with_name(f"Abbruch-{stamp}-{uuid4().hex[:12]}"))
        if os.path.lexists(backup) or os.path.lexists(fertig):
            raise stopp(ziel)
        try:
            ziel.rename(backup)
        except OSError as exc:
            raise RuntimeError(f"Programmordner belegt. Fenster schließen und erneut versuchen.\n"
                               f"Close the other windows and retry.\n{ziel}") from exc
        print(f"Abbruch aufbewahrt / Kept interrupted setup\n{backup}", flush=True)

    if not ziel.exists():
        ziel.mkdir()
    schreiben(start, startmarke(ziel))
    for name in DATEIEN:
        src, dst = lokal(quelle / name), lokal(ziel / name)
        dst.parent.mkdir(exist_ok=True)
        with dst.open("xb") as datei:
            datei.write(src.read_bytes())
    if katalog(ziel) != hashes:
        raise OSError("Kopie fehlerhaft. / Copy did not match.")
    umgebung = lokal(ziel / ".venv")
    umgebung.mkdir()
    venv.EnvBuilder(with_pip=False).create(umgebung)
    beleg = nachweis(ziel, hashes)
    with tempfile.TemporaryDirectory(prefix="RoomEQ-") as tmp:
        env = dict(os.environ, USERPROFILE=tmp, HOME=tmp,
                   LOCALAPPDATA=str(Path(tmp) / "Local"), APPDATA=str(Path(tmp) / "Roaming"))
        subprocess.run([str(python(ziel)), "-I", "-B", "-X", "utf8", "-m", "unittest",
                        "discover", "-s", "tests", "-v"], cwd=ziel, env=env, check=True)
    if nachweis(ziel, katalog(ziel)) != beleg:
        raise OSError("Dateien geändert. / Files changed.")
    schreiben(fertig, beleg)
    return True


def verknuepfung(ziel):
    """Create a link on a local Windows desktop only after explicit consent."""
    import ctypes
    import winreg

    desk = ctypes.create_unicode_buffer(32768)
    # CSIDL_DESKTOPDIRECTORY plus DONT_VERIFY. Do not visit redirected shares.
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x4010, None, 0, desk):
        raise OSError
    desktop = lokal(Path(desk.value))
    name = lokal(desktop / "RoomEQ Plan.lnk")
    if name.exists():
        return
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as key:
        system = Path(winreg.QueryValueEx(key, "SystemRoot")[0])
    shell = lokal(system / "System32/WindowsPowerShell/v1.0/powershell.exe")
    with tempfile.TemporaryDirectory(dir=desktop) as tmp:
        temp = Path(tmp) / name.name
        code = """$ErrorActionPreference = 'Stop'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($env:PLAN_LINK)
$link.TargetPath = $env:PLAN_TARGET
$link.WorkingDirectory = $env:PLAN_BASE
$link.Save()"""
        env = dict(os.environ, PLAN_LINK=str(temp), PLAN_BASE=str(ziel),
                   PLAN_TARGET=str(ziel / "RoomEQ-Plan.cmd"))
        subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", code],
                       check=True, env=env, timeout=30)
        # Windows rename refuses an existing destination.
        lokal(temp).rename(lokal(name))


def starten(ziel, neu):
    if neu:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        if messagebox.askyesno("RoomEQ Plan", "Verknüpfung auf dem Desktop anlegen?\n"
                               "Create a desktop shortcut?", parent=root, default="no"):
            try:
                verknuepfung(ziel)
            except (OSError, ValueError, subprocess.SubprocessError):
                messagebox.showwarning("RoomEQ Plan", "Keine Verknüpfung. Einrichten.cmd startet RoomEQ Plan.\n"
                                       "No shortcut. Use Einrichten.cmd to start RoomEQ Plan.", parent=root)
        root.destroy()
    subprocess.run([str(python(ziel)), "-I", "-B", "-X", "utf8", str(ziel / "planprobe.py")],
                   cwd=ziel, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stille Übung einrichten / Install the silent exercise")
    parser.add_argument("ordner", nargs="?", help="Install and test only, no interactive start")
    ziel = parser.parse_args().ordner
    if sys.version_info < (3, 11) or sys.platform != "win32":
        sys.exit("Windows mit Python ab 3.11 erforderlich. / Windows with Python 3.11 or later required.")
    try:
        import tkinter as tk
    except ImportError:
        sys.exit("Python mit Tcl/Tk installieren. / Install Python with Tcl/Tk.")
    try:
        pfad = Path(ziel).absolute() if ziel else standard()
        neu = einrichten(pfad)
        print("RoomEQ Plan eingerichtet und geprüft. / Setup and tests passed." if neu else
              "Einrichtung vorhanden. / Already installed.")
        if ziel is None:
            starten(pfad, neu)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, tk.TclError) as exc:
        sys.exit(f"Einrichtung oder Start fehlgeschlagen. Ordner prüfen. / Setup or launch failed. Check folder. {exc}")
