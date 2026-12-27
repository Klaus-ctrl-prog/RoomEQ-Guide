"""One hidden Tcl/Tk interpreter per test process with individual test windows."""
import atexit
import tkinter as tk

from fenster import hide_test_window

_host = None


def neu():
    global _host
    if _host is None:
        host = tk.Tk()
        hide_test_window(host)
        atexit.register(host.destroy)
        _host = host
    win = tk.Toplevel(_host)
    hide_test_window(win)
    return win


def fehler(win, callback):
    """Tk routes callbacks through the root, even for Toplevel children."""
    host = win.master
    prior = host.report_callback_exception
    host.report_callback_exception = callback

    def restore(event):
        if event.widget is win and host.report_callback_exception is callback:
            host.report_callback_exception = prior

    win.bind("<Destroy>", restore, add="+")
