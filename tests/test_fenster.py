"""Real widget layout with a simulated work area. No audio or REW."""
import sys
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fenster
import planprobe
import prueffenster


class Area(unittest.TestCase):
    def test_window(self):
        root = prueffenster.neu()
        self.addCleanup(root.destroy)
        with (patch.object(planprobe.automatik, "offen", return_value=([], [])),
              patch.object(fenster, "work_area", return_value=(36, 30, 1080, 650))):
            planprobe.Fenster(root)
            # Tk resolves geometry while withdrawn. Never map a test window.
            root.update()
            self.assertEqual(float(root.attributes("-alpha")), 0)
            self.assertFalse(root.attributes("-topmost"))
            self.assertEqual(root.state(), "withdrawn")
            self.assertFalse(root.winfo_ismapped())
            if sys.platform == "win32":
                self.assertTrue(root.attributes("-disabled"))
            self.assertGreater(root.winfo_width(), 1)
            self.assertGreater(root.winfo_height(), 1)
            self.assertTrue(root.geometry().endswith("+36+30"), root.geometry())
            self.assertLessEqual(root.winfo_rootx() + root.winfo_width(), 1116)
            self.assertLessEqual(root.winfo_rooty() + root.winfo_height(), 680)
            root.geometry("+64+52")
            root.update()
            self.assertTrue(root.geometry().endswith("+64+52"))
            self.assertFalse(root.winfo_ismapped())


    def test_no_activation_while_replacing_controls(self):
        for _ in range(2):
            window = prueffenster.neu()
            try:
                events = []
                for event in ("<Map>", "<FocusIn>"):
                    window.bind(event, lambda e, seen=events: seen.append(e.type), add="+")
                for _ in range(3):
                    button = tk.Button(window)
                    button.pack()
                    window.update()
                    button.destroy()
                window.update()
                self.assertFalse(events)
                self.assertFalse(window.winfo_ismapped())
                if sys.platform == "win32":
                    import ctypes

                    user = ctypes.WinDLL("user32")
                    user.GetActiveWindow.restype = ctypes.c_void_p
                    self.assertIsNone(user.GetActiveWindow())
            finally:
                window.destroy()

    def test_one_interpreter_two_layouts(self):
        left = prueffenster.neu()
        self.addCleanup(left.destroy)
        right = prueffenster.neu()
        self.addCleanup(right.destroy)
        self.assertIs(left.tk, right.tk)
        self.assertIsNot(left, right)
        for w in (left.master, left, right):
            assert isinstance(w, (tk.Tk, tk.Toplevel))
            self.assertEqual(w.state(), "withdrawn")
            self.assertEqual(float(w.attributes("-alpha")), 0)
        captured = []
        prueffenster.fehler(left, lambda typ, value, trace: captured.append(str(value)))
        left.after_idle(lambda: 1 / 0)
        left.update()
        self.assertEqual(captured, ["division by zero"])
