"""The widgets of ttk, with a flatter look, and the ones that only ttk has."""

import math
import tkinter as tk

from . import _base, _widgets
from ._base import TclError, app, boolean, color, face, whole

FLAT = {"background": "#d9d9d9", "relief": "flat"}
STYLED = {"background", "foreground", "font", "borderwidth", "relief", "padding", "anchor", "width", "fieldbackground", "troughcolor", "bordercolor", "rowheight"}
tclobjs_to_py = dict


def setup_master(master=None):
    return master or tk._get_default_root()


class Style:
    _settings, _maps, _theme = {}, {}, "default"

    def __init__(self, master=None):
        self.master = setup_master(master)

    def configure(self, style, query_opt=None, **options):
        if query_opt:
            return Style._settings.get(style, {}).get(query_opt, "")
        Style._settings.setdefault(style, {}).update(options)
        app.layout = app.dirty = True

    def map(self, style, query_opt=None, **options):
        if query_opt:
            return Style._maps.get(style, {}).get(query_opt, [])
        Style._maps.setdefault(style, {}).update(options)
        app.dirty = True

    def lookup(self, style, option, state=None, default=None):
        return lookup(style, option, state or (), default if default is not None else "")

    def layout(self, style, layoutspec=None):
        return layoutspec or []

    def element_create(self, *_, **__):
        pass

    def element_names(self):
        return ()

    def element_options(self, name):
        return ()

    def theme_names(self):
        return ("clam", "alt", "default", "classic")

    def theme_use(self, name=None):
        if name is None:
            return Style._theme
        if name not in self.theme_names():
            raise TclError(f"can't find package ttk::theme::{name}")
        Style._theme = name

    def theme_create(self, *_, **__):
        pass

    theme_settings = theme_create


def lookup(style, option, state=(), default=None):
    names = [style] + [style.split(".", i)[-1] for i in range(1, style.count(".") + 1)] + ["."]
    for name in names:
        for *states, value in Style._maps.get(name, {}).get(option, ()):
            words = [word for one in states for word in (one.split() if isinstance(one, str) else one)]
            if all((word[1:] not in state) if word.startswith("!") else word in state for word in words):
                return value
    for name in names:
        if option in Style._settings.get(name, {}):
            return Style._settings[name][option]
    return default


class Widget(_widgets.Widget):
    """The style and the states of a ttk widget."""
    _style = "TFrame"

    def _create(self):
        self._states, self._given = set(), set()
        super()._create()

    def configure(self, cnf=None, **options):
        if isinstance(cnf, str):
            return super().configure(cnf)
        options = {**(cnf or {}), **options}
        if not options:
            return super().configure()
        self._given |= {self._full(name) for name in options}
        if "padding" in options:
            self._options["padding"] = options["padding"]
        if "state" in options:
            self._states.discard("disabled")
            self._states.discard("readonly")
            if options["state"] in ("disabled", "readonly"):
                self._states.add(options["state"])
        return super().configure(**options)

    config = configure

    def _pads(self, name):
        padding = self._options.get("padding") or lookup(self._options.get("style") or self._style, "padding") or None
        if padding is None:
            return super()._pads(name)
        values = [whole(value) for value in (padding.split() if isinstance(padding, str) else padding if isinstance(padding, (tuple, list)) else [padding])]
        return values[0] if name == "padx" or len(values) == 1 else values[1]

    def _styled(self, name):
        states = set(self._states)
        if app.pointed is self and "disabled" not in states:
            states.add("active")
        if app.focus is self:
            states.add("focus")
        if getattr(self, "_armed", False):
            states.add("pressed")
        if isinstance(self, _widgets.Checkbutton) and self._on():
            states.add("selected")
        return lookup(self._options.get("style") or self._style, name, states)

    def _color(self, name):
        if name not in self._given:
            wanted = {"activebackground": "background", "activeforeground": "foreground", "disabledforeground": "foreground"}.get(name, name)
            value = self._styled("fieldbackground") if name == "background" and isinstance(self, _widgets.Entry) else self._styled(wanted)
            if value:
                return color(value)
        return super()._color(name)

    def _request(self):
        font = self._styled("font") if "font" in self._options and "font" not in self._given else None
        if font:
            self._options["font"] = font
        return super()._request()

    def state(self, statespec=None):
        if statespec is None:
            return tuple(self._states)
        for word in ([statespec] if isinstance(statespec, str) else statespec):
            (self._states.discard if word.startswith("!") else self._states.add)(word.lstrip("!"))
        if "state" in self._options:
            self._options["state"] = "disabled" if "disabled" in self._states else "readonly" if "readonly" in self._states else "normal"
        app.dirty = True

    def instate(self, statespec, callback=None, *args, **kw):
        states = set(self._states) | ({"selected"} if isinstance(self, _widgets.Checkbutton) and self._on() else set())
        result = all((word[1:] not in states) if word.startswith("!") else word in states for word in ([statespec] if isinstance(statespec, str) else statespec))
        return callback(*args, **kw) if result and callback else result

    def identify(self, x, y):
        return ""


def themed(base, style, **defaults):
    own = {**base.DEFAULTS, "style": "", "padding": "", "class": "", **defaults}
    return type(base.__name__, (Widget, base), {"DEFAULTS": own, "_style": style, "_class_name": style, "__module__": __name__})


Frame = themed(_widgets.Frame, "TFrame")
LabelFrame = Labelframe = themed(_widgets.LabelFrame, "TLabelframe", borderwidth=1)
Label = themed(_widgets.Label, "TLabel", borderwidth=0, anchor="w", justify="left")
Checkbutton = themed(_widgets.Checkbutton, "TCheckbutton", anchor="w")
Radiobutton = themed(_widgets.Radiobutton, "TRadiobutton", anchor="w")
Entry = themed(_widgets.Entry, "TEntry", highlightthickness=1, borderwidth=0, highlightbackground="#9a9a9a", highlightcolor=_widgets.HIGHLIGHT)
Spinbox = themed(_widgets.Spinbox, "TSpinbox", highlightthickness=1, borderwidth=0, highlightbackground="#9a9a9a", highlightcolor=_widgets.HIGHLIGHT)
Menubutton = themed(_widgets.Menubutton, "TMenubutton", relief="raised", borderwidth=1, indicatoron=1)
Scrollbar = themed(_widgets.Scrollbar, "TScrollbar")
PanedWindow = Panedwindow = themed(_widgets.PanedWindow, "TPanedwindow", borderwidth=0)
PanedWindow.pane = _widgets.PanedWindow.paneconfigure


class Button(Widget, _widgets.Button):
    DEFAULTS = {**_widgets.Button.DEFAULTS, "style": "", "padding": "", "class": "", "background": "#e4e4e4", "activebackground": "#f0f0f0", "borderwidth": 1, "padx": 10, "pady": 5}
    _style = _class_name = "TButton"

    def _draw_frame(self, items, x, y, clip, background=None, relief=None):
        edge = _widgets.HIGHLIGHT if app.focus is self else "#9a9a9a"
        fill = _base.shade(background, 0.88) if relief == "sunken" else background
        items.append(((self._serial, "box"), ["rectangle", clip, x + 0.5, y + 0.5, self._width - 1, self._height - 1, fill, edge, 1, 4, None]))
        return clip


class Scale(Widget, _widgets.Scale):
    DEFAULTS = {**_widgets.Scale.DEFAULTS, "style": "", "class": "", "resolution": 0.0, "showvalue": 0, "orient": "horizontal", "to": 1.0, "sliderlength": 16, "borderwidth": 0}
    _style = _class_name = "TScale"

    def _shown(self, value):
        return str(value)

    def get(self, x=None, y=None):
        return float(self._value)


class LabeledScale(Frame):
    def __init__(self, master=None, variable=None, from_=0, to=10, **options):
        super().__init__(master, **options)
        self._variable = variable or tk.IntVar(self)
        self.label, self.scale = Label(self, textvariable=self._variable), Scale(self, variable=self._variable, from_=from_, to=to, command=lambda value: self._variable.set(int(float(value))))
        self.label.pack()
        self.scale.pack(fill="x")

    value = property(lambda self: self._variable.get(), lambda self, value: self._variable.set(value))


class Separator(Widget):
    DEFAULTS = {**FLAT, "borderwidth": 0, "cursor": "", "orient": "horizontal", "style": "", "class": "", "takefocus": ""}
    _style = _class_name = "TSeparator"

    def _natural(self):
        return 2, 2

    def _draw(self, items, x, y, clip):
        items.append(((self._serial, "line"), ["rectangle", clip, x, y, self._width, self._height, "#9a9a9a", None, 0, 0, None]))


class Sizegrip(Widget):
    DEFAULTS = {**FLAT, "borderwidth": 0, "cursor": "", "style": "", "class": "", "takefocus": ""}
    _style = _class_name = "TSizegrip"

    def _natural(self):
        return 14, 14


class Progressbar(Widget):
    DEFAULTS = {**FLAT, "borderwidth": 0, "cursor": "", "orient": "horizontal", "length": 100, "mode": "determinate", "maximum": 100, "value": 0.0, "variable": "", "phase": 0,
                "style": "", "class": "", "takefocus": "", "text": "", "font": "TkDefaultFont", "foreground": "#000000"}
    _style = _class_name = "TProgressbar"
    _timer = None

    def _value(self):
        variable = self._options["variable"]
        try:
            return float(variable._value if variable else self._options["value"])
        except (TypeError, ValueError):
            return 0.0

    def step(self, amount=None):
        value = (self._value() + float(1 if amount is None else amount)) % float(self._options["maximum"])
        self._options["value"] = value
        if self._options["variable"]:
            self._options["variable"].set(value)
        app.dirty = True

    def start(self, interval=None):
        self.stop()

        def again():
            if self._alive:
                self.step()
                self._timer = self.after(interval or 50, again)
        self._timer = self.after(interval or 50, again)

    def stop(self):
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None

    def _natural(self):
        long = whole(self._options["length"])
        return (long, 20) if self._options["orient"] == "horizontal" else (20, long)

    def _draw(self, items, x, y, clip):
        across, part = str(self._options["orient"]) == "horizontal", max(0, min(1, self._value() / float(self._options["maximum"] or 1)))
        ink = color(self._styled("background") or "#4a90d9")
        items.append(((self._serial, "box"), ["rectangle", clip, x + 0.5, y + 0.5, self._width - 1, self._height - 1, color(self._styled("troughcolor") or "#c3c3c3"), "#9a9a9a", 1, 0, None]))
        long = (self._width if across else self._height) - 2
        start, size = (part * long * 0.75, long * 0.25) if self._options["mode"] == "indeterminate" else (0, long * part)
        if size > 0:
            place = (x + 1 + start, y + 1, size, self._height - 2) if across else (x + 1, y + self._height - 1 - start - size, self._width - 2, size)
            items.append(((self._serial, "bar"), ["rectangle", clip, *place, ink, None, 0, 0, None]))


class Combobox(Entry):
    DEFAULTS = {**Entry.DEFAULTS, "values": (), "postcommand": "", "height": 10}
    _style = _class_name = "TCombobox"
    _opened = None

    def _values(self):
        values = self._options["values"]
        return [str(value) for value in (values.split() if isinstance(values, str) else values)]

    def _natural(self):
        width, height = super()._natural()
        return width + 20, height + 2

    def current(self, newindex=None):
        if newindex is None:
            return self._values().index(self._value) if self._value in self._values() else -1
        self.set(self._values()[newindex])

    def set(self, value):
        self._value, self._cursor, self._marked = str(value), len(str(value)), None
        if self._options["textvariable"]:
            self._options["textvariable"].set(str(value))
        app.dirty = True

    def _open(self):
        if self._options["postcommand"]:
            app.call(self._options["postcommand"])
        menu = tk.Menu(self, tearoff=0, background="#ffffff")

        def choose(value):
            self.set(value)
            self.event_generate("<<ComboboxSelected>>")
        for value in self._values():
            menu.add_command(label=value, command=lambda value=value: choose(value))
        x, y = self._place()
        menu.post(x, y + self._height)
        self._opened = menu

    def _on_ButtonPress(self, event):
        self.focus_set()
        if self._disabled():
            return
        if self._options["state"] == "readonly" or event.x > self._width - 22:
            if self._opened is None or self._opened._panel is None:
                self._open()
        else:
            super()._on_ButtonPress(event)

    def _on_KeyPress(self, event):
        values = self._values()
        if event.keysym in ("Up", "Down") and values:
            place = max(0, min(self.current() + (1 if event.keysym == "Down" else -1), len(values) - 1))
            self.current(place)
            self.event_generate("<<ComboboxSelected>>")
        else:
            return super()._on_KeyPress(event)

    def _draw(self, items, x, y, clip):
        super()._draw(items, x, y, clip)
        left, middle = x + self._width - 20, y + self._height / 2
        items.append(((self._serial, "button"), ["rectangle", clip, left, y + 2, 18, self._height - 4, "#e4e4e4", None, 0, 0, None]))
        items.append(((self._serial, "arrow"), ["path", clip, [left + 5, middle - 2, left + 13, middle - 2, left + 9, middle + 3], True, False, "#333333", None, 0]))


class OptionMenu(Menubutton):
    def __init__(self, master, variable, default=None, *values, **options):
        command = options.pop("command", None)
        options.pop("direction", None)
        super().__init__(master, textvariable=variable, **options)
        self._chosen, self._command = variable, command
        self._options["menu"] = tk.Menu(self, tearoff=0)
        self.set_menu(default, *values)

    def set_menu(self, default=None, *values):
        menu = self._options["menu"]
        menu.delete(0, "end")

        def choose(value):
            self._chosen.set(value)
            if self._command:
                self._command(value)
        for value in values:
            menu.add_command(label=value, command=lambda value=value: choose(value))
        if default:
            self._chosen.set(default)


class Notebook(Widget):
    DEFAULTS = {**FLAT, "borderwidth": 0, "cursor": "", "width": 0, "height": 0, "padding": "", "style": "", "class": "", "takefocus": "", "font": "TkDefaultFont", "foreground": "#000000"}
    _style = _class_name = "TNotebook"

    def _create(self):
        super()._create()
        self._pages, self._selected = [], None      # [(widget, options)]

    def _interactive(self):
        return True

    def add(self, child, **options):
        old = next((one for one in self._pages if one[0] is child), None)
        if old:
            old[1].update(options, state="normal")
        else:
            self._pages.append((child, {"text": "", "state": "normal", "image": "", "sticky": "nsew", "padding": 0, "underline": -1, "compound": "none", **options}))
            child._manager, child._place_options = "notebook", {"in": self}
        if self._selected is None:
            self._selected = child
        app.layout = True

    def insert(self, pos, child, **options):
        self.add(child, **options)
        page = self._pages.pop(next(i for i, one in enumerate(self._pages) if one[0] is child))
        self._pages.insert(len(self._pages) if pos == "end" else self.index(pos), page)

    def index(self, tab_id):
        if tab_id == "end":
            return len(self._pages)
        if tab_id == "current":
            return next((i for i, one in enumerate(self._pages) if one[0] is self._selected), -1)
        if isinstance(tab_id, int):
            return tab_id
        if str(tab_id).startswith("@"):
            x = int(str(tab_id)[1:].split(",")[0])
            return next((i for i, (left, width) in enumerate(self._places()) if left <= x < left + width), "")
        return next(i for i, one in enumerate(self._pages) if str(one[0]) == str(tab_id))

    def tabs(self):
        return tuple(str(one[0]) for one in self._pages)

    def tab(self, tab_id, option=None, **options):
        own = self._pages[self.index(tab_id)][1]
        if options:
            own.update(options)
            app.layout = app.dirty = True
            return None
        return own[option] if option else dict(own)

    def select(self, tab_id=None):
        if tab_id is None:
            return str(self._selected) if self._selected is not None else ""
        chosen = self._pages[self.index(tab_id)][0]
        if chosen is not self._selected:
            self._selected, app.layout = chosen, True
            self.event_generate("<<NotebookTabChanged>>")

    def _drop(self, tab_id, forget):
        place = self.index(tab_id)
        child, options = self._pages[place]
        child._mapped = False
        if forget:
            del self._pages[place]
            child._manager = None
        else:
            options["state"] = "hidden"
        if child is self._selected:
            rest = [one[0] for one in self._pages if one[1]["state"] == "normal"]
            self._selected = rest[min(place, len(rest) - 1)] if rest else None
        app.layout = True

    def forget(self, tab_id):
        self._drop(tab_id, True)

    def hide(self, tab_id):
        self._drop(tab_id, False)

    def enable_traversal(self):
        pass

    def _bar(self):
        return face(self._options["font"]).line + 10

    def _places(self):
        font, x, found = face(self._options["font"]), 2, []
        for _, options in self._pages:
            width = 0 if options["state"] == "hidden" else font.width(str(options["text"])) + 20
            found.append((x, width))
            x += width
        return found

    def _request(self):
        sizes = [child._request() for child, _ in self._pages if child._alive]
        width = whole(self._options["width"] or 0) or max((size[0] for size in sizes), default=0)
        height = whole(self._options["height"] or 0) or max((size[1] for size in sizes), default=0)
        places = self._places()
        return max(width + 4, places[-1][0] + places[-1][1] + 4 if places else 0), height + self._bar() + 4

    def _arrange(self):
        self._pages = [one for one in self._pages if one[0]._alive]
        for child, _ in self._pages:
            if child is self._selected:
                child._resize(2, self._bar() + 1, self._width - 4, self._height - self._bar() - 3)
                child._arrange()
            else:
                child._mapped = False

    def _on_ButtonPress(self, event):
        if event.y < self._bar():
            place = self.index(f"@{event.x},{event.y}")
            if place != "" and self._pages[place][1]["state"] != "disabled":
                self.select(place)

    def _draw(self, items, x, y, clip):
        font, bar, key, background = face(self._options["font"]), self._bar(), self._serial, self._color("background")
        items.append(((key, "back"), ["rectangle", clip, x, y, self._width, self._height, background, None, 0, 0, None]))
        items.append(((key, "page"), ["rectangle", clip, x + 0.5, y + bar - 0.5, self._width - 1, self._height - bar, background, "#9a9a9a", 1, 0, None]))
        for number, ((child, options), (left, width)) in enumerate(zip(self._pages, self._places())):
            if width:
                chosen = child is self._selected
                top = y + (1 if chosen else 4)
                items.append(((key, "tab", number), ["rectangle", clip, x + left + 0.5, top + 0.5, width - 2, y + bar - top, background if chosen else "#c3c3c3", "#9a9a9a", 1, 0, None]))
                if chosen:
                    items.append(((key, "join", number), ["rectangle", clip, x + left + 1, y + bar - 2, width - 3, 3, background, None, 0, 0, None]))
                ink = "#a3a3a3" if options["state"] == "disabled" else self._color("foreground")
                items.append(((key, "text", number), ["text", clip, x + left + 9, top + 4 + font.ascent, str(options["text"]), font.css, ink, 0, False]))


class Treeview(Widget, _widgets.Scrolled):
    DEFAULTS = {**FLAT, "background": "#ffffff", "borderwidth": 1, "cursor": "", "columns": (), "displaycolumns": "#all", "height": 10, "selectmode": "extended", "show": ("tree", "headings"),
                "padding": "", "style": "", "class": "", "takefocus": "", "xscrollcommand": "", "yscrollcommand": "", "font": "TkDefaultFont", "foreground": "#000000", "state": "normal"}
    _style = _class_name = "Treeview"

    def _create(self):
        super()._create()
        self._data, self._tree = {"": {"open": True, "parent": None}}, {"": []}
        self._cols, self._heads, self._top, self._chosen, self._focused, self._tags_own, self._tag_actions, self._count, self._resizing = {}, {}, 0, [], "", {}, {}, 0, None

    def _interactive(self):
        return True

    def _takes_focus(self):
        return True

    def _names(self):
        columns = self._options["columns"]
        return tuple(columns.split()) if isinstance(columns, str) else tuple(map(str, columns))

    def _shown_columns(self):
        names, wanted = self._names(), self._options["displaycolumns"]
        if wanted not in ("#all", ("#all",), "", ()):
            names = tuple(names[one] if isinstance(one, int) else str(one) for one in (wanted.split() if isinstance(wanted, str) else wanted))
        return (("#0",) if "tree" in self._parts() else ()) + names

    def _parts(self):
        show = self._options["show"]
        return show.split() if isinstance(show, str) else tuple(show)

    def _column_name(self, column):
        text = str(column)
        if text.startswith("#") and text != "#0":
            return self._shown_columns()[int(text[1:]) - (0 if "tree" in self._parts() else 1)]
        return self._names()[column] if isinstance(column, int) else text

    def column(self, column, option=None, **options):
        name = self._column_name(column)
        if name != "#0" and name not in self._names():
            raise TclError(f"Invalid column index {column}")
        own = self._cols.setdefault(name, {"id": name, "width": 200, "minwidth": 20, "stretch": 1, "anchor": "w"})
        if options:
            own.update(options)
            app.layout = app.dirty = True
            return None
        return own[option] if option else dict(own)

    def heading(self, column, option=None, **options):
        name = self._column_name(column)
        if name != "#0" and name not in self._names():
            raise TclError(f"Invalid column index {column}")
        own = self._heads.setdefault(name, {"text": "", "image": "", "anchor": "center", "command": ""})
        if options:
            own.update(options)
            app.dirty = True
            return None
        return own[option] if option else dict(own)

    # Rows

    def _need(self, item):
        item = str(item)
        if item not in self._data:
            raise TclError(f"Item {item} not found")
        return item

    def insert(self, parent, index, iid=None, **options):
        parent = self._need(parent)
        if iid is None:
            self._count += 1
            iid = f"I{self._count:03X}"
        iid = str(iid)
        if iid in self._data:
            raise TclError(f"Item {iid} already exists")
        values = options.pop("values", ())
        own = {"text": "", "image": "", "open": False, "tags": (), **options, "values": self._clean(values), "parent": parent}
        own["tags"] = (own["tags"],) if isinstance(own["tags"], str) and own["tags"] else tuple(own["tags"])
        self._data[iid], self._tree[iid] = own, []
        rows = self._tree[parent]
        rows.insert(len(rows) if index == "end" else int(index), iid)
        app.dirty = True
        self._tell_scroll()
        return iid

    @staticmethod
    def _clean(values):
        return tuple(values.split()) if isinstance(values, str) else tuple(values) if isinstance(values, (tuple, list)) else (values,)

    def item(self, item, option=None, **options):
        own = self._data[self._need(item)]
        if options:
            if "values" in options:
                options["values"] = self._clean(options["values"])
            if "tags" in options:
                options["tags"] = (options["tags"],) if isinstance(options["tags"], str) else tuple(options["tags"])
            own.update(options)
            app.dirty = True
            return None
        found = {name: value for name, value in own.items() if name != "parent"}
        return found[option] if option else found

    def set(self, item, column=None, value=None):
        own, names = self._data[self._need(item)], self._names()
        values = [*own["values"], *[""] * (len(names) - len(own["values"]))]
        if column is None:
            return dict(zip(names, values))
        place = names.index(self._column_name(column))
        if value is None:
            return values[place]
        values[place] = value
        own["values"], app.dirty = tuple(values), True

    def delete(self, *items):
        for item in [one for item in items for one in (item if isinstance(item, (tuple, list)) else (item,))]:
            item = self._need(item)
            self.delete(*list(self._tree[item]))
            self._tree[self._data[item]["parent"]].remove(item)
            del self._data[item], self._tree[item]
            if item in self._chosen:
                self._chosen.remove(item)
        app.dirty = True
        self._tell_scroll()

    def detach(self, *items):
        for item in items:
            self._tree[self._data[item]["parent"]].remove(item)
            self._data[item]["parent"] = None
        app.dirty = True

    def move(self, item, parent, index):
        old = self._data[self._need(item)]["parent"]
        if old is not None:
            self._tree[old].remove(item)
        rows = self._tree[self._need(parent)]
        rows.insert(len(rows) if index == "end" else int(index), item)
        self._data[item]["parent"], app.dirty = parent, True

    reattach = move

    def exists(self, item):
        return str(item) in self._data

    def get_children(self, item=None):
        return tuple(self._tree[self._need(item or "")])

    def set_children(self, item, *children):
        self._tree[item] = list(children)
        app.dirty = True

    def parent(self, item):
        return self._data[self._need(item)]["parent"] or ""

    def index(self, item):
        return self._tree[self._data[self._need(item)]["parent"]].index(str(item))

    def next(self, item):
        rows, place = self._tree[self.parent(item)], self.index(item)
        return rows[place + 1] if place + 1 < len(rows) else ""

    def prev(self, item):
        rows, place = self._tree[self.parent(item)], self.index(item)
        return rows[place - 1] if place else ""

    def _visible(self):
        found = []

        def visit(parent, depth):
            for item in self._tree[parent]:
                found.append((item, depth))
                if self._data[item]["open"] and self._tree[item]:
                    visit(item, depth + 1)
        visit("", 0)
        return found

    # Selection

    def selection(self):
        return tuple(self._chosen)

    def _select(self, items):
        items = [str(one) for item in items for one in (item if isinstance(item, (tuple, list)) else (item,))]
        if items != self._chosen:
            self._chosen, app.dirty = items, True
            self.event_generate("<<TreeviewSelect>>")

    def selection_set(self, *items):
        self._select(items)

    def selection_add(self, *items):
        self._select([*self._chosen, *(item for item in items if item not in self._chosen)])

    def selection_remove(self, *items):
        self._select([item for item in self._chosen if item not in items])

    def selection_toggle(self, *items):
        for item in items:
            (self.selection_remove if item in self._chosen else self.selection_add)(item)

    def focus(self, item=None):
        if item is None:
            return self._focused
        self._focused = str(item)

    def see(self, item):
        parent = self._data[self._need(item)]["parent"]
        while parent:
            self._data[parent]["open"], parent = True, self._data[parent]["parent"]
        place, shown = [one[0] for one in self._visible()].index(str(item)), self._rows_shown()
        self._top = min(self._top, place) if place < self._top else max(self._top, place - shown + 1)
        app.dirty = True
        self._tell_scroll()

    def tag_configure(self, tagname, option=None, **options):
        own = self._tags_own.setdefault(tagname, {})
        if options:
            own.update(options)
            app.dirty = True
            return None
        return own.get(option, "") if option else dict(own)

    def tag_bind(self, tagname, sequence=None, callback=None):
        return self._bind_to(self._tag_actions.setdefault(tagname, {}), sequence, callback, None)

    def tag_has(self, tagname, item=None):
        return tagname in self._data[item]["tags"] if item is not None else tuple(name for name, own in self._data.items() if tagname in own.get("tags", ()))

    # Places

    def _line(self):
        return whole(lookup(self._options["style"] or self._style, "rowheight") or face(self._options["font"]).line + 4)

    def _head(self):
        return face(self._options["font"]).line + 8 if "headings" in self._parts() else 0

    def _widths(self):
        names = self._shown_columns()
        widths = [whole(self.column(name)["width"]) for name in names]
        extra, stretching = self._width - 2 - sum(widths), [i for i, name in enumerate(names) if boolean(self.column(name)["stretch"])]
        if extra > 0 and stretching:
            for number, i in enumerate(stretching):
                widths[i] += extra * (number + 1) // len(stretching) - extra * number // len(stretching)
        return list(zip(names, widths))

    def _rows_shown(self):
        return max(1, (self._height - self._head() - 2) // self._line()) if self._mapped else whole(self._options["height"])

    def identify_row(self, y):
        place, rows = (y - self._head() - 1) // self._line() + self._top, self._visible()
        return rows[int(place)][0] if y > self._head() and 0 <= place < len(rows) else ""

    def identify_column(self, x):
        left, shift = 1, 0 if "tree" in self._parts() else 1
        for number, (_, width) in enumerate(self._widths()):
            if left <= x < left + width:
                return f"#{number + shift}"
            left += width
        return ""

    def identify_region(self, x, y):
        return "heading" if y <= self._head() and self._head() else ("tree" if self.identify_column(x) == "#0" else "cell") if self.identify_row(y) else "nothing"

    def identify(self, component, x, y):
        return {"row": self.identify_row(y), "item": self.identify_row(y), "column": self.identify_column(x), "region": self.identify_region(x, y)}.get(component, "")

    def bbox(self, item, column=None):
        app.arrange()
        rows = [one[0] for one in self._visible()]
        place = rows.index(str(item)) - self._top
        if not 0 <= place < self._rows_shown():
            return ""
        left, top = 1, 1 + self._head() + place * self._line()
        for name, width in self._widths():
            if column is not None and name == self._column_name(column):
                return left, top, width, self._line()
            left += width
        return 1, top, left - 1, self._line()

    def yview(self, *args):
        count, shown = max(1, len(self._visible())), self._rows_shown()
        if not args:
            return self._top / count, min(1.0, (self._top + shown) / count)
        self._top = round(float(args[1]) * count) if args[0] == "moveto" else self._top + int(args[1]) * (shown if str(args[2]).startswith("page") else 1)
        self._top, app.dirty = max(0, min(self._top, count - shown)), True
        self._tell_scroll()

    def _natural(self):
        return sum(whole(self.column(name)["width"]) for name in self._shown_columns()) + 2, whole(self._options["height"]) * self._line() + self._head() + 2

    def _on_ButtonPress(self, event):
        self.focus_set()
        name = self._column_name(self.identify_column(event.x)) if self.identify_column(event.x) else None
        if self._head() and event.y <= self._head():
            left = 1
            for one, width in self._widths():
                left += width
                if abs(event.x - left) < 5:
                    self._resizing = one, left - width
                    return
            command = self._heads.get(name, {}).get("command")
            if command:
                app.call(command)
            return
        item = self.identify_row(event.y)
        if not item:
            return
        depth = next(depth for one, depth in self._visible() if one == item)
        if name == "#0" and self._tree[item] and event.x < 22 + depth * 20 or (getattr(event, "times", 1) == 2 and self._tree[item]):
            own = self._data[item]
            own["open"], app.dirty = not own["open"], True
            if own["open"]:
                self._focused = item
                self.event_generate("<<TreeviewOpen>>")
            else:
                self.event_generate("<<TreeviewClose>>")
            self._tell_scroll()
            if name == "#0" and event.x < 22 + depth * 20:
                return
        self._focused = item
        mode = str(self._options["selectmode"])
        if mode == "extended" and event.state & 4:
            self.selection_toggle(item)
        elif mode == "extended" and event.state & 1 and self._chosen:
            rows = [one[0] for one in self._visible()]
            first, last = sorted((rows.index(self._chosen[0]), rows.index(item)))
            self._select(rows[first:last + 1])
        elif mode != "none":
            self._select([item])
        for tag in self._data[item]["tags"]:
            action = _base.best_binding(self._tag_actions.get(tag, {}), "ButtonPress", event.num, event.state, getattr(event, "times", 1), app.history)
            if action:
                app.run_all(action, event)

    def _on_Motion(self, event):
        if self._resizing and event.state & 0x100:
            name, left = self._resizing
            self.column(name, width=max(20, event.x - left), stretch=0)

    def _on_ButtonRelease(self, event):
        self._resizing = None

    def _on_KeyPress(self, event):
        rows = [one[0] for one in self._visible()]
        step = {"Up": -1, "Down": 1}.get(event.keysym)
        if step and rows:
            place = max(0, min((rows.index(self._focused) if self._focused in rows else -1) + step, len(rows) - 1))
            self._focused = rows[place]
            self._select([rows[place]])
            self.see(rows[place])
        elif event.keysym in ("Left", "Right") and self._focused in self._data and self._focused:
            self._data[self._focused]["open"], app.dirty = event.keysym == "Right", True

    def _draw(self, items, x, y, clip):
        font, key, head, line = face(self._options["font"]), self._serial, self._head(), self._line()
        field = color(self._styled("fieldbackground") or self._styled("background") or self._options["background"])
        items.append(((key, "box"), ["rectangle", clip, x + 0.5, y + 0.5, self._width - 1, self._height - 1, field, "#9a9a9a", 1, 0, None]))
        widths, rows = self._widths(), self._visible()
        self._top = max(0, min(self._top, len(rows) - self._rows_shown()))
        write = lambda name, box, text, anchor, ink, start=0, use=font: text and items.append(((key, *name), [
            "text", box, round(box[0] + ((box[2] - use.width(text)) / 2 if anchor == "center" else start + 4 if "w" in anchor else box[2] - use.width(text) - 4)),
            round(box[1] + (box[3] - use.line) / 2 + use.ascent), text, use.css, ink, 0, use.underline]))
        left = x + 1
        for number, (name, width) in enumerate(widths if head else ()):
            heading, box = self._heads.get(name, {"text": "", "anchor": "center"}), _base.crossing(clip, (left, y + 1, width, head))
            if box:
                style = "Treeview.Heading"
                items.append(((key, "head", number), ["rectangle", box, left, y + 1, width - 1, head - 1, color(lookup(style, "background", (), "") or "#d9d9d9"), None, 0, 0, None]))
                write(("name", number), (left, y + 1, width, head), str(heading["text"]), str(heading["anchor"]), color(lookup(style, "foreground", (), "") or "#000000"), 0, face(lookup(style, "font", (), "") or font))
            left += width
        area = _base.crossing(clip, (x + 1, y + head + 1, self._width - 2, self._height - head - 2))
        if not area:
            return
        for row, (item, depth) in enumerate(rows[self._top:self._top + self._rows_shown() + 1]):
            own, top, options = self._data[item], y + 1 + head + row * line, {}
            for tag in own["tags"]:
                options.update({name: value for name, value in self._tags_own.get(tag, {}).items() if name not in options})
            chosen = item in self._chosen
            background = lookup(self._options["style"] or self._style, "background", ("selected",)) if chosen and Style._maps else None
            background = (background or _widgets.HIGHLIGHT) if chosen else options.get("background")
            if background:
                items.append(((key, "row", row), ["rectangle", area, x + 1, top, self._width - 2, line, color(background), None, 0, 0, None]))
            ink = "#ffffff" if chosen else color(options.get("foreground") or self._styled("foreground") or self._options["foreground"])
            use, left, values = face(options.get("font") or font), x + 1, dict(zip(self._names(), own["values"]))
            for number, (name, width) in enumerate(widths):
                box = _base.crossing(area, (left, top, width, line))
                if box:
                    if name == "#0":
                        if self._tree[item]:
                            write(("open", row), (left + depth * 20, top, 20, line), "▾" if own["open"] else "▸", "center", ink)
                        write(("cell", row, number), (left, top, width, line), str(own["text"]), "w", ink, 18 + depth * 20, use)
                    else:
                        write(("cell", row, number), (left, top, width, line), str(values.get(name, "")), str(self.column(name)["anchor"]), ink, 0, use)
                left += width
