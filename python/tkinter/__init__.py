"""tkinter for PyPAM 2: the windows are drawn in the page. Written for PyPAM; it does not use Tcl/Tk."""

import _page

from . import _base
from ._base import (BooleanVar, DoubleVar, Event, EventType, EXCEPTION, IntVar, Misc, READABLE, StringVar, TclError, TclVersion, TkVersion, Variable,
                    WRITABLE, Wm, app, boolean as getboolean)
from ._base import Managed as Pack
from ._canvas import Canvas
from ._images import BitmapImage, Image, PhotoImage
from ._widgets import (Button, Checkbutton, Entry, Frame, Label, LabelFrame, Listbox, Menu, Menubutton, Message, OptionMenu, PanedWindow, Radiobutton,
                       Scale, Scrollbar, Spinbox, Text, Widget)
from .constants import *

Place = Grid = Pack
BaseWidget = Widget
getint, getdouble = int, float
wantobjects = 1
_support_default_root = True
_default_root = None


def NoDefaultRoot():
    global _support_default_root, _default_root
    _support_default_root, _default_root, app.default_root = False, None, None


def _get_default_root(what=None):
    if not _support_default_root:
        raise RuntimeError("No master specified and tkinter is configured to not support default root")
    if app.default_root is None:
        if what:
            raise RuntimeError(f"Too early to {what}: no default root window")
        Tk()
    return app.default_root


def mainloop(n=0):
    _get_default_root("run the main loop").mainloop(n)


def image_names():
    from ._images import images
    return tuple(images)


def image_types():
    return ("photo", "bitmap")


class Tk(_base.Window):
    _class_name = "Tk"

    def __init__(self, screenName=None, baseName=None, className="Tk", useTk=True, sync=False, use=None):
        global _default_root
        self._set_up_window(None, {}, className[:1].lower() + className[1:], bool(app.windows))
        if app.default_root is None and _support_default_root:
            app.default_root = _default_root = self

    def destroy(self):
        global _default_root
        if not self._alive:
            return
        super().destroy()
        if app.default_root is self:
            app.default_root = _default_root = None
        if not app.windows:
            app.timers.clear()
            app.idle.clear()

    def report_callback_exception(self, exc, val, tb):
        _base.report(exc, val, tb)

    def loadtk(self):
        pass


def Tcl(*_, **__):
    raise _base.missing("Tcl()")


class Toplevel(_base.Window):
    _class_name = "Toplevel"

    def __init__(self, master=None, cnf=None, **options):
        master = master if master is not None else _get_default_root()
        self._set_up_window(master, {**(cnf or {}), **options}, master._root()._title, True)
        app.dirty = True


for _name, _one in list(globals().items()):
    if isinstance(_one, type) and _one.__module__.startswith("tkinter."):
        _one.__module__ = "tkinter"
del _name, _one


def _flush():
    """Shows what changed, before the program stops to calculate or to read the terminal."""
    if app.windows:
        app.refresh(force=True)


def _svg():
    """The windows as a picture, for the step-by-step view."""
    from ._picture import picture
    app.arrange()
    return picture()
