"""One hidden Tcl/Tk interpreter per test process with individual test windows."""
import atexit
import sys
import tkinter as tk

from fenster import hide_test_window

_host = None


def _init_hidden_host(host):
    """Let Tk initialise its first Windows wrapper inside an unmanaged frame."""
    # Even a withdrawn first window can be activated by Tk 8.6.15
    # (tkWinWm.c, UpdateWrapper). Defer the host until Tk has initialised
    # an embedded child instead. Its container is never packed or mapped.
    container = tk.Frame(host, container=True)
    child = tk.Toplevel(host, use=container.winfo_id())
    host.transient(child)
    host.update_idletasks()
    host.transient("")
    child.destroy()
    container.destroy()
    host.update_idletasks()
    if host.state() != "withdrawn" or host.winfo_ismapped():
        raise RuntimeError("Hidden test host required")


def neu():
    global _host
    if _host is None:
        host = tk.Tk()
        try:
            hide_test_window(host)
            if sys.platform == "win32":
                _init_hidden_host(host)
        except BaseException:
            host.destroy()
            raise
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
