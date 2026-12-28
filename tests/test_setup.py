"""No desktop or real installation is touched by these branch tests."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planpaket as paket


class Setup(unittest.TestCase):
    def setUp(self):
        pfad = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = pfad / "Übung mit Leerzeichen"
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=str(self.root)))
        self.ziel = paket.standard()
        self.assertEqual(self.ziel, self.root / "RoomEQ-Guide" / "Programm-0.3.0")

    def test_plan_package(self):
        marker = paket.startmarke(self.ziel)
        self.assertEqual((marker["programm"], marker["version"]), ("RoomEQ Plan", "0.3.0"))
        self.assertIn("RoomEQ-Plan.cmd", paket.DATEIEN)
        self.assertNotIn("RoomEQ-Guide.cmd", paket.DATEIEN)
        self.assertTrue((Path(paket.__file__).parent / "RoomEQ-Plan.cmd").is_file())

    def test_no_overwrite(self):
        self.ziel.mkdir(parents=True)
        marker = self.ziel / "Erhalten"
        marker.write_bytes(b"private")
        with self.assertRaises(ValueError):
            paket.einrichten(self.ziel)
        self.assertEqual(list(self.ziel.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"private")

    def test_first_and_second_launch(self):
        def venv(pfad):
            (pfad/"Scripts").mkdir()
            (pfad/"Scripts/python.exe").write_bytes(b"test")
            (pfad/"pyvenv.cfg").write_bytes(b"test")
        with patch.object(paket.venv.EnvBuilder, "create", side_effect=venv) as create, \
             patch.object(paket.subprocess, "run") as run, \
             patch("tkinter.Tk"), patch("tkinter.messagebox.askyesno", return_value=False) as ask, \
             patch.object(paket, "verknuepfung") as link:
            for expected in (True, False):
                neu = paket.einrichten(self.ziel)
                self.assertIs(neu, expected)
                paket.starten(self.ziel, neu)
            self.assertEqual(1, create.call_count)
            self.assertEqual(3, run.call_count)
            self.assertIn("unittest", run.call_args_list[0].args[0])
            self.assertEqual(run.call_args_list[1].args, run.call_args_list[2].args)
            ask.assert_called_once()
            link.assert_not_called()
            ask.return_value = True
            paket.starten(self.ziel, True)
            link.assert_called_once_with(self.ziel)
            (self.ziel / "planprobe.py").write_bytes(b"modified")
            with self.assertRaises(ValueError):
                paket.einrichten(self.ziel)
            self.assertEqual((self.ziel / "planprobe.py").read_bytes(), b"modified")

    @patch("builtins.print")
    def test_interrupted_setup(self, info):
        def venv(pfad):
            (pfad / "Scripts").mkdir()
            (pfad / "Scripts/python.exe").write_bytes(b"test")
            (pfad / "pyvenv.cfg").write_bytes(b"test")
        original = Path.open

        def kopieren(pfad, *args, **kwargs):
            if pfad == self.ziel / paket.DATEIEN[1]:
                raise OSError("copy")
            return original(pfad, *args, **kwargs)

        uebung = self.ziel.parent / "Uebungen" / "Probe-123"
        uebung.mkdir(parents=True)
        stand = uebung / "Stand.json"
        stand.write_bytes(b"unchanged")
        zeit = stand.stat().st_mtime_ns
        for stelle in ("copy", "venv", "tests"):
            with self.subTest(stelle=stelle):
                alt = set(self.ziel.parent.glob("Abbruch-*"))
                with patch.object(paket.venv.EnvBuilder, "create",
                                  side_effect=OSError("venv") if stelle == "venv" else venv), \
                     patch.object(paket.subprocess, "run", side_effect=OSError("tests")), \
                     patch.object(Path, "open", kopieren if stelle == "copy" else original), \
                     self.assertRaisesRegex(OSError, stelle):
                    paket.einrichten(self.ziel)
                self.assertFalse((self.ziel / "Fertig.json").exists())
                self.assertTrue((self.ziel / "Start.json").is_file())
                def bestand(folder):
                    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}
                vorher = bestand(self.ziel)
                with patch.object(paket.venv.EnvBuilder, "create", side_effect=venv), \
                     patch.object(paket.subprocess, "run"):
                    self.assertTrue(paket.einrichten(self.ziel))
                    self.assertFalse(paket.einrichten(self.ziel))
                sicherung, = set(self.ziel.parent.glob("Abbruch-*")) - alt
                self.assertIn(str(sicherung), info.call_args.args[0])
                self.assertEqual(vorher, bestand(sicherung))
                self.assertEqual(stand.read_bytes(), b"unchanged")
                self.assertEqual(stand.stat().st_mtime_ns, zeit)
                self.ziel = self.ziel.with_name(self.ziel.name + "-neu")

    def test_wrong_marker_and_finished(self):
        self.ziel.mkdir(parents=True)
        start = self.ziel / "Start.json"
        paket.schreiben(start, paket.startmarke(self.ziel.parent))
        with self.assertRaises(ValueError) as exc:
            paket.einrichten(self.ziel)
        self.assertIn(str(self.ziel), str(exc.exception))
        self.assertIn("Einrichten.cmd", str(exc.exception))
        start.write_text(paket.json.dumps(paket.startmarke(self.ziel)), "utf8")
        (self.ziel / "Fertig.json").write_bytes(b"invalid")
        with self.assertRaises(ValueError) as exc:
            paket.einrichten(self.ziel)
        self.assertIn(str(self.ziel), str(exc.exception))
        self.assertFalse(list(self.ziel.parent.glob("Abbruch-*")))
        with self.assertRaises(ValueError):
            paket.einrichten(self.ziel.parent / "Uebungen" / "Probe")
        self.assertFalse((self.ziel.parent / "Uebungen").exists())

    def test_simultaneous_setup(self):
        # The first setup is in its test phase. A second, independent process
        # must refuse to start and leave the first attempt alone.
        def zeitgleich(*args, **kwargs):
            status = paket.subprocess.Popen(
                [sys.executable, "-I", "-B", "-X", "utf8", "planpaket.py", str(self.ziel)],
                cwd=Path(paket.__file__).parent, stdout=paket.subprocess.PIPE,
                stderr=paket.subprocess.STDOUT)
            with status:
                output = status.communicate(timeout=45)[0].decode("utf8")
            self.assertNotEqual(status.returncode, 0)
            self.assertIn("Setup busy", output)
            self.assertFalse(list(self.ziel.parent.glob("Abbruch-*")))

        with patch.object(paket.subprocess, "run", side_effect=zeitgleich):
            # Do not intercept subprocess.run used internally by venv.
            def venv(pfad):
                (pfad / "Scripts").mkdir()
                (pfad / "Scripts/python.exe").write_bytes(b"test")
                (pfad / "pyvenv.cfg").write_bytes(b"test")
            with patch.object(paket.venv.EnvBuilder, "create", side_effect=venv):
                self.assertTrue(paket.einrichten(self.ziel))
        self.assertTrue((self.ziel / "Fertig.json").is_file())
