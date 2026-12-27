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
            root.deiconify()
            root.update()
            self.assertEqual(float(root.attributes("-alpha")), 0)
            self.assertFalse(root.attributes("-topmost"))
            self.assertTrue(root.winfo_ismapped())
            self.assertTrue(root.geometry().endswith("+36+30"), root.geometry())
            self.assertLessEqual(root.winfo_rootx() + root.winfo_width(), 1116)
            self.assertLessEqual(root.winfo_rooty() + root.winfo_height(), 680)
            root.geometry("+64+52")
            root.update()
            self.assertTrue(root.geometry().endswith("+64+52"))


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
