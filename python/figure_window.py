"""The matplotlib backend of a running program, chosen with MPLBACKEND=module://figure_window.

A figure that only shows something becomes a picture below the terminal, and the program continues. A figure that
reacts (mpl_connect, widgets) or moves (animations, plt.pause) opens in a window, like those of tkinter.
"""

import io
import time
import tkinter

from matplotlib import _api
from matplotlib._pylab_helpers import Gcf
from matplotlib.backend_bases import FigureManagerBase, KeyEvent, LocationEvent, MouseButton, MouseEvent, TimerBase, cursors
from matplotlib.backends.backend_agg import FigureCanvasAgg

import pictures

KEYS = {"Return": "enter", "BackSpace": "backspace", "Prior": "pageup", "Next": "pagedown", "Escape": "escape", "Up": "up", "Down": "down", "Left": "left",
        "Right": "right", "Shift_L": "shift", "Shift_R": "shift", "Control_L": "control", "Control_R": "control", "Alt_L": "alt", "Alt_R": "alt", "space": " ",
        "Tab": "tab", "Delete": "delete", "Home": "home", "End": "end", "Insert": "insert"}


class Timer(TimerBase):
    """The timer of animations."""
    waiting = None

    def _timer_start(self):
        self._timer_stop()
        self.waiting = tkinter.app.add_timer(self.interval, self._again)

    def _again(self):
        self.waiting = None
        self._on_timer()
        if self.waiting is None and not self._single and self.callbacks:
            self.waiting = tkinter.app.add_timer(self.interval, self._again)

    def _timer_stop(self):
        if self.waiting is not None:
            tkinter.app.cancel(self.waiting)
            self.waiting = None


class FigureCanvas(FigureCanvasAgg):
    _timer_cls = Timer
    supports_blit = False
    window = photo = None
    drawn = False

    @_api.classproperty
    def manager_class(cls):
        return Window

    def moves(self):
        """Whether the program reacts to events of this figure, or animates it."""
        own = ("matplotlib.figure", "matplotlib.backend", "matplotlib._pylab_helpers", "matplotlib.pyplot")
        functions = (one() for found in self.callbacks.callbacks.values() for one in found.values())
        return any(function is not None and not (getattr(function, "__module__", None) or "").startswith(own) for function in functions)

    def takes_keys(self):
        """Whether functions of the program receive the keys, and not only the ones of matplotlib."""
        functions = [one() for name in ("key_press_event", "key_release_event") for one in self.callbacks.callbacks.get(name, {}).values()]
        return any(function is not None and not (getattr(function, "__module__", None) or "").startswith("matplotlib.") for function in functions)

    # The window

    def open(self):
        if self.window is not None:
            return
        width, height = self.get_width_height()
        temporary = tkinter._default_root is None
        self.window = window = tkinter.Tk() if temporary else tkinter.Toplevel()
        window.title(self.manager.get_window_title())
        self.area = area = tkinter.Canvas(window, width=width, height=height, highlightthickness=0, background="white")
        area.pack()
        window.protocol("WM_DELETE_WINDOW", self.closed)
        for sequence, action in {"<Motion>": self.moved, "<ButtonPress>": self.pressed, "<ButtonRelease>": self.released, "<MouseWheel>": self.wheel, "<KeyPress>": self.key,
                                 "<KeyRelease>": self.key, "<Enter>": self.entered, "<Leave>": self.left}.items():
            area.bind(sequence, action)
        area._uses_keys = self.takes_keys
        area.focus_set()
        self.show()

    def closed(self):
        from matplotlib.backend_bases import CloseEvent
        window, self.window = self.window, None
        if window is not None:
            CloseEvent("close_event", self)._process()
            window.destroy()
            Gcf.destroy(self.manager)

    def show(self):
        """Puts the last drawing in the window."""
        self.drawn = True
        if self.window is None:
            return
        FigureCanvasAgg.draw(self)
        from PIL import Image
        data = io.BytesIO()
        Image.frombuffer("RGBA", self.get_width_height(physical=True), self.buffer_rgba()).convert("RGB").save(data, "PNG", compress_level=1)
        photo = tkinter.PhotoImage(master=self.window, data=data.getvalue())
        if self.photo is None:
            self.area.create_image(0, 0, image=photo, anchor="nw", tags="figure")
        else:
            self.area.itemconfigure("figure", image=photo)
            tkinter._images.images.pop(str(self.photo), None)
        self.photo = photo

    def draw(self):
        if self.window is None:
            FigureCanvasAgg.draw(self)
        else:
            self.show()

    def draw_idle(self):
        if self.window is None:
            self.stale = True
        elif self.drawn:        # many changes, one drawing
            self.drawn = False
            tkinter.app.add_timer(None, self.show)

    def blit(self, bbox=None):
        self.draw_idle()

    def flush_events(self):
        tkinter.app.update()

    def start_event_loop(self, timeout=0):
        """plt.pause() and plt.waitforbuttonpress()."""
        limit = time.monotonic() + timeout if timeout > 0 else None
        self._looping = True
        app = tkinter.app
        while self._looping and (limit is None or time.monotonic() < limit) and (app.windows or limit is not None):
            app.update()
            app.wait(limit)
        app.refresh(force=True)

    def stop_event_loop(self):
        self._looping = False

    def set_cursor(self, cursor):
        if self.window is not None:
            self.area.configure(cursor={cursors.HAND: "hand2", cursors.MOVE: "fleur", cursors.SELECT_REGION: "crosshair", cursors.WAIT: "watch",
                                        cursors.RESIZE_HORIZONTAL: "sb_h_double_arrow", cursors.RESIZE_VERTICAL: "sb_v_double_arrow"}.get(cursor, ""))

    # Events

    def place(self, event):
        return event.x, self.get_width_height()[1] - event.y

    @staticmethod
    def buttons(event):
        return [button for mask, button in ((0x100, MouseButton.LEFT), (0x200, MouseButton.MIDDLE), (0x400, MouseButton.RIGHT)) if event.state & mask]

    @staticmethod
    def modifiers(event):
        return [name for mask, name in ((1, "shift"), (4, "ctrl"), (8, "alt")) if event.state & mask]

    def moved(self, event):
        MouseEvent("motion_notify_event", self, *self.place(event), buttons=self.buttons(event), modifiers=self.modifiers(event), guiEvent=event)._process()

    def pressed(self, event):
        self.area.focus_set()
        times = tkinter.app.clicks[4]
        MouseEvent("button_press_event", self, *self.place(event), event.num, dblclick=times == 2, modifiers=self.modifiers(event), guiEvent=event)._process()

    def released(self, event):
        MouseEvent("button_release_event", self, *self.place(event), event.num, modifiers=self.modifiers(event), guiEvent=event)._process()

    def wheel(self, event):
        MouseEvent("scroll_event", self, *self.place(event), step=event.delta / 120, modifiers=self.modifiers(event), guiEvent=event)._process()

    def key(self, event):
        name = KEYS.get(event.keysym) or (event.keysym.lower() if event.keysym.startswith("F") and len(event.keysym) > 1 else event.char if event.char.isprintable() and event.char else event.keysym)
        if event.state & 4 and name != "control":
            name = f"ctrl+{event.keysym}"
        KeyEvent("key_press_event" if event.type == tkinter.EventType.KeyPress else "key_release_event", self, name, *self.place(event), guiEvent=event)._process()

    def entered(self, event):
        LocationEvent("figure_enter_event", self, *self.place(event), guiEvent=event)._process()

    def left(self, event):
        LocationEvent("figure_leave_event", self, *self.place(event), guiEvent=event)._process()

    def picture(self):
        data = io.BytesIO()
        self.figure.savefig(data, format="png", dpi=self.figure.dpi * pictures.SHARPER)
        return data.getvalue()


class Window(FigureManagerBase):
    shown = None

    @classmethod
    def pyplot_show(cls, *, block=None):
        managers = Gcf.get_all_fig_managers()
        if block is False:          # show(block=False), and pause()
            for manager in managers:
                manager.canvas.open()
            tkinter.app.refresh(force=True)
            return
        moving = [manager for manager in managers if manager.canvas.window is not None or manager.canvas.moves()]
        for manager in managers:
            if manager not in moving:
                pictures.send(manager.canvas.picture())
                Gcf.destroy(manager)
        for manager in moving:
            manager.canvas.open()
        tkinter.app.stopped = False
        tkinter.app.loop(lambda: not any(manager.canvas.window is not None for manager in moving) or tkinter.app.stopped or cls.still(moving))

    @staticmethod
    def still(managers):
        """An animation that ended and does not react to anything: the program continues, and the last picture stays."""
        app = tkinter.app
        return not app.timers and not app.idle and not any(manager.canvas.moves() for manager in managers)

    def show(self):
        self.canvas.open()
        tkinter.app.refresh(force=True)

    def destroy(self, *args):
        window, self.canvas.window = self.canvas.window, None
        if window is not None and window._alive:
            window.destroy()

    def set_window_title(self, title):
        self._title = title
        if self.canvas.window is not None:
            self.canvas.window.title(title)

    def get_window_title(self):
        return getattr(self, "_title", f"Figure {self.num}")

    def resize(self, width, height):
        if self.canvas.window is not None:
            self.canvas.area.configure(width=width, height=height)

    def full_screen_toggle(self):
        pictures.post(type="fullscreen", on=True)


FigureManager = Window
