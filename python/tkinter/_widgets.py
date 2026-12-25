"""The widgets."""

import json
import math
import re
import time

from . import _base
from ._base import BACKGROUND, Managed, Misc, TclError, app, boolean, color, crossing, face, flatten, pair, pixels, shade, whole
from ._images import image_named

HIGHLIGHT = "#4a6984"
FOCUS = {"highlightbackground": BACKGROUND, "highlightcolor": "#000000", "highlightthickness": 1, "takefocus": ""}
COMMON = {"background": BACKGROUND, "borderwidth": 0, "cursor": "", "relief": "flat"}
WRITTEN = {**COMMON, **FOCUS, "font": "TkDefaultFont", "foreground": "#000000", "activebackground": "#ececec", "activeforeground": "#000000",
           "disabledforeground": "#a3a3a3", "text": "", "textvariable": "", "image": "", "compound": "none", "bitmap": "", "anchor": "center", "justify": "center",
           "width": 0, "height": 0, "padx": 1, "pady": 1, "wraplength": 0, "underline": -1, "state": "normal"}


class Widget(Managed, Misc):
    DEFAULTS = COMMON

    def __init__(self, master=None, cnf=None, **options):
        options = {**(cnf or {}), **options}
        if master is None:
            from . import _get_default_root
            master = _get_default_root()
        name = options.pop("name", None)
        class_name = options.pop("class_", None) or options.pop("class", None)
        if class_name:
            self._class_name = class_name
        if not isinstance(master, Misc):
            raise AttributeError(f"'{type(master).__name__}' object has no attribute 'tk'")
        self._set_up(master, name)
        self._options = dict(self.DEFAULTS)
        for kind, option, value in _base.chosen_options:
            if option in self._options and kind in (None, type(self).__name__):
                self._options[option] = value
        self._create()
        try:
            self.configure(**options)
        except TclError:
            master.children.pop(self._name, None)
            raise

    def _create(self):
        pass

    @property
    def _border(self):
        return whole(self._options.get("borderwidth") or 0)

    @property
    def _ring(self):
        return whole(self._options.get("highlightthickness") or 0)

    def _color(self, name):
        return color(self._options.get(name) or "") if self._options.get(name) else None

    def _draw_frame(self, items, x, y, clip, background=None, relief=None):
        """The ring of the focus, the border and the background. Returns the clip of the inside."""
        ring, border = self._ring, self._border
        if ring:
            items.append(((self._serial, "ring"), ["rectangle", clip, x, y, self._width, self._height,
                                                   self._color("highlightcolor" if app.focus is self else "highlightbackground"), None, 0, 0, None]))
        self._box(items, x + ring, y + ring, self._width - 2 * ring, self._height - 2 * ring, clip, background or self._color("background"),
                  relief or self._options["relief"], border)
        edge = ring + border
        return crossing(clip, (x + edge, y + edge, max(0, self._width - 2 * edge), max(0, self._height - 2 * edge)))


class Frame(Widget):
    _class_name = "Frame"
    DEFAULTS = {**COMMON, **FOCUS, "highlightthickness": 0, "takefocus": 0, "width": 0, "height": 0, "padx": 0, "pady": 0, "class": "Frame", "colormap": "",
                "visual": "", "container": 0}

    def _draw(self, items, x, y, clip):
        self._draw_frame(items, x, y, clip)


class LabelFrame(Frame):
    _class_name = "Labelframe"
    DEFAULTS = {**Frame.DEFAULTS, "borderwidth": 2, "relief": "groove", "text": "", "font": "TkDefaultFont", "foreground": "#000000", "labelanchor": "nw", "labelwidget": ""}

    def _title_height(self):
        return face(self._options["font"]).line if self._options["text"] else 0

    def _edge(self):
        left, top, right, bottom = super()._edge()
        return left, max(top, self._title_height() + self._pads("pady")), right, bottom

    def _request(self):
        width, height = super()._request()
        return max(width, face(self._options["font"]).width(self._options["text"]) + 24), height

    def _draw(self, items, x, y, clip):
        background, font, text = self._color("background"), face(self._options["font"]), str(self._options["text"])
        half = self._title_height() // 2
        items.append(((self._serial, "back"), ["rectangle", clip, x, y, self._width, self._height, background, None, 0, 0, None]))
        self._box(items, x, y + half, self._width, self._height - half, clip, background, self._options["relief"], self._border)
        if text:
            width, anchor = font.width(text), self._options["labelanchor"]
            left = x + (self._width - width) / 2 if anchor in ("n", "s") else x + self._width - width - 12 if "e" in anchor else x + 10
            items.append(((self._serial, "gap"), ["rectangle", clip, left - 3, y, width + 6, font.line, background, None, 0, 0, None]))
            items.append(((self._serial, "text"), ["text", clip, left, y + font.ascent, text, font.css, self._color("foreground"), 0, font.underline]))


class Written(Widget):
    """A widget with a text, an image or both: Label, Button, Checkbutton and Radiobutton."""

    def _text(self):
        variable = self._options.get("textvariable")
        value = variable._value if variable else self._options["text"]
        return " ".join(map(str, value)) if isinstance(value, (tuple, list)) else str(value)

    def _image(self):
        return image_named(self._options["image"])

    def _lines(self, limit=0):
        font, found = face(self._options["font"]), []
        limit = limit or whole(self._options["wraplength"] or 0)
        for line in self._text().replace("\t", "    ").split("\n"):
            found += wrap(line, font, limit) if limit > 0 else [line]
        return found

    def _space(self):
        """What the text does not use on the left, such as the box of a Checkbutton."""
        return 0

    def _content(self):
        font, image, lines = face(self._options["font"]), self._image(), self._lines()
        text = (max(map(font.width, lines)), len(lines) * font.line) if self._text() else (0, 0)
        if image is None:
            return text
        compound = self._options["compound"]
        if compound in ("none", "") or not self._text():
            return image.width(), image.height()
        if compound in ("left", "right"):
            return image.width() + text[0] + 4, max(image.height(), text[1])
        if compound == "center":
            return max(image.width(), text[0]), max(image.height(), text[1])
        return max(image.width(), text[0]), image.height() + text[1] + 2

    def _natural(self):
        font, (width, height) = face(self._options["font"]), self._content()
        wide, high, only_image = whole(self._options["width"] or 0), whole(self._options["height"] or 0), self._image() is not None
        if wide > 0:
            width = wide if only_image else wide * font.width("0")
        elif wide < 0:
            width = max(width, -wide * font.width("0"))
        if high > 0:
            height = high if only_image else high * font.line
        elif not only_image:
            height = max(height, font.line)
        edge = 2 * (self._border + self._ring)
        return math.ceil(width + self._space() + 2 * self._pads("padx") + edge), math.ceil(height + 2 * self._pads("pady") + edge)

    def _draw(self, items, x, y, clip):
        disabled, active = self._disabled(), self._options["state"] == "active" or (app.pointed is self and self._lights())
        background = self._color("activebackground" if active and not disabled else "background")
        inside = self._draw_frame(items, x, y, clip, background, self._relief())
        if inside is not None:
            self._draw_content(items, x, y, inside, self._color("disabledforeground") if disabled else self._color("activeforeground" if active else "foreground"))

    def _lights(self):
        return False

    def _relief(self):
        return self._options["relief"]

    def _draw_content(self, items, x, y, clip, ink):
        edge, space = self._border + self._ring, self._space()
        font, image, lines = face(self._options["font"]), self._image(), self._lines()
        width, height = self._content()
        left, top, room_x, room_y = x + edge + self._pads("padx") + space, y + edge + self._pads("pady"), self._width - 2 * edge - 2 * self._pads("padx") - space, \
            self._height - 2 * edge - 2 * self._pads("pady")
        left, top = _base.stick(str(self._options["anchor"]), left, top, room_x, room_y, width, height)
        if self._relief() == "sunken" and isinstance(self, Button):
            left, top = left + 1, top + 1
        compound, text = self._options["compound"], self._text()
        if image is not None:
            wide, high = image.width(), image.height()
            alone = compound in ("none", "") or not text
            place_x = left if compound == "left" else left + width - wide if compound == "right" else left + (width - wide) / 2
            place_y = top if compound == "top" else top + height - high if compound == "bottom" else top + (height - high) / 2
            if wide and high:
                items.append(((self._serial, "image"), ["image", clip, round(place_x), round(place_y), wide, high, image._source()]))
            if alone:
                return
            if compound == "left":
                left, width = left + wide + 4, width - wide - 4
            elif compound == "right":
                width -= wide + 4
            elif compound == "top":
                top, height = top + high + 2, height - high - 2
            elif compound == "bottom":
                height -= high + 2
        top += (height - len(lines) * font.line) / 2
        most = max(map(font.width, lines), default=0)
        left += (width - most) / 2 if image is not None else 0
        draw_lines(items, (self._serial, "text"), clip, left, top, lines, font, ink, self._options["justify"], most)


def wrap(line, font, limit):
    found, current = [], ""
    for word in re.findall(r"\S+\s*|\s+", line):
        if current and font.width((current + word).rstrip()) > limit:
            found.append(current.rstrip())
            current = ""
        while font.width(word.rstrip()) > limit and len(word) > 1:
            cut = next((i for i in range(len(word), 1, -1) if font.width(word[:i]) <= limit), 1)
            found.append(word[:cut])
            word = word[cut:]
        current += word
    return [*found, current.rstrip()] if current or not found else found


def draw_lines(items, key, clip, x, y, lines, font, ink, justify="left", width=None):
    for number, line in enumerate(lines):
        if line:
            left = x if justify == "left" or width is None else x + (width - font.width(line)) * (0.5 if justify == "center" else 1)
            items.append(((*key, number), ["text", clip, round(left, 1), round(y + number * font.line + font.ascent, 1), line, font.css, ink, 0, font.underline]))


class Label(Written):
    _class_name = "Label"
    DEFAULTS = {**WRITTEN, "highlightthickness": 0, "borderwidth": 1, "takefocus": 0}


class Pressed(Written):
    """What reacts to a click or to the space bar."""
    _armed = False

    def _interactive(self):
        return True

    def _takes_focus(self):
        return True

    def _lights(self):
        return True

    def _on_Enter(self, event):
        app.dirty = True

    def _on_Leave(self, event):
        app.dirty = True

    def _on_ButtonPress(self, event):
        if event.num == 1:
            self._armed = app.dirty = True

    def _on_ButtonRelease(self, event):
        if event.num == 1 and self._armed:
            self._armed, app.dirty = False, True
            if app.pointed is self and not self._disabled():
                self.invoke()

    def _on_KeyPress(self, event):
        if event.keysym == "space":
            self.invoke()
        elif event.keysym in ("Tab", "ISO_Left_Tab"):
            self._next_focus(-1 if event.state & 1 else 1).focus_set()

    def invoke(self):
        if self._disabled():
            return ""
        command = self._options["command"]
        return app.call(command) if command else ""

    def flash(self):
        pass

    def _relief(self):
        return "sunken" if self._armed and app.pointed is self and not self._disabled() else self._options["relief"]


class Button(Pressed):
    _class_name = "Button"
    DEFAULTS = {**WRITTEN, "borderwidth": 2, "relief": "raised", "padx": 10, "pady": 4, "command": "", "default": "disabled", "overrelief": "", "repeatdelay": 0,
                "repeatinterval": 0}


class Checkbutton(Pressed):
    _class_name = "Checkbutton"
    DEFAULTS = {**WRITTEN, "borderwidth": 1, "command": "", "variable": "", "onvalue": 1, "offvalue": 0, "indicatoron": 1, "selectcolor": "#ffffff", "selectimage": "",
                "offrelief": "raised", "overrelief": "", "tristatevalue": "", "tristateimage": ""}
    _round = False

    def _create(self):
        self._own = _base.IntVar(self, 0)

    def _space(self):
        return 20 if boolean(self._options["indicatoron"]) else 0

    def _variable(self):
        return self._options["variable"] or self._own

    def _on(self):
        return str(self._variable()._value) == str(self._options["onvalue"]) or (self._variable()._value is True and str(self._options["onvalue"]) == "1")

    def _relief(self):
        if boolean(self._options["indicatoron"]):
            return self._options["relief"]
        return "sunken" if self._on() or self._armed else "raised"

    def _draw_content(self, items, x, y, clip, ink):
        super()._draw_content(items, x, y, clip, ink)
        if not self._space():
            return
        edge = self._border + self._ring + self._pads("padx")
        width, height = self._content()
        left, _ = _base.stick(str(self._options["anchor"]), x + edge, y, self._width - 2 * edge, self._height, width + 20, 14)
        top, fill, key = round(y + (self._height - 14) / 2), self._color("selectcolor"), self._serial
        left = round(left)
        if self._round:
            items.append(((key, "mark"), ["oval", clip, left + 0.5, top + 0.5, 13, 13, fill, "#7a7a7a", 1, None]))
            if self._on():
                items.append(((key, "on"), ["oval", clip, left + 4, top + 4, 6, 6, ink, None, 0, None]))
        else:
            items.append(((key, "mark"), ["rectangle", clip, left + 0.5, top + 0.5, 13, 13, fill, "#7a7a7a", 1, 0, None]))
            if self._on():
                items.append(((key, "on"), ["path", clip, [left + 3, top + 7, left + 6, top + 10, left + 11, top + 4], False, False, None, ink, 2, "round"]))

    def select(self):
        self._variable().set(self._options["onvalue"])

    def deselect(self):
        self._variable().set(self._options["offvalue"])

    def toggle(self):
        (self.deselect if self._on() else self.select)()

    def invoke(self):
        if not self._disabled():
            self.toggle()
            return super().invoke()


class Radiobutton(Checkbutton):
    _class_name = "Radiobutton"
    DEFAULTS = {**{name: value for name, value in Checkbutton.DEFAULTS.items() if name not in ("onvalue", "offvalue")}, "value": ""}
    _round = True

    def _on(self):
        return str(self._variable()._value) == str(self._options["value"])

    def select(self):
        self._variable().set(self._options["value"])

    def deselect(self):
        self._variable().set("")

    def invoke(self):
        if not self._disabled():
            self.select()
            return Pressed.invoke(self)


class Message(Label):
    _class_name = "Message"
    DEFAULTS = {**Label.DEFAULTS, "aspect": 150, "justify": "left"}

    def _lines(self, limit=0):
        width = whole(self._options["width"] or 0)
        if not width:
            font, text = face(self._options["font"]), self._text()
            width = max(60, math.sqrt(font.width(text) * font.line * float(self._options["aspect"]) / 100) * 1.15)
        return super()._lines(width)

    def _natural(self):
        (width, height), edge = self._content(), 2 * (self._border + self._ring)
        return math.ceil(max(width, whole(self._options["width"] or 0)) + 2 * self._pads("padx") + edge), math.ceil(height + 2 * self._pads("pady") + edge)


# ---------------------------------------------------------------------- One line of text

class Entry(Widget):
    _class_name = "Entry"
    _takes_text = True
    DEFAULTS = {**COMMON, **FOCUS, "background": "#ffffff", "borderwidth": 1, "relief": "sunken", "cursor": "xterm", "font": "TkTextFont", "foreground": "#000000",
                "disabledbackground": BACKGROUND, "disabledforeground": "#a3a3a3", "readonlybackground": BACKGROUND, "exportselection": 1,
                "insertbackground": "#000000", "insertborderwidth": 0, "insertofftime": 300, "insertontime": 600, "insertwidth": 2, "justify": "left",
                "selectbackground": HIGHLIGHT, "selectborderwidth": 0, "selectforeground": "#ffffff", "show": "", "state": "normal", "textvariable": "",
                "validate": "none", "validatecommand": "", "invalidcommand": "", "width": 20, "xscrollcommand": ""}

    def _create(self):
        self._value, self._cursor, self._marked, self._first = "", 0, None, 0       # _marked: (start, end) selected; _first: pixels hidden on the left

    def _interactive(self):
        return True

    def _takes_focus(self):
        return True

    def _shown_text(self):
        show = self._options["show"]
        return str(show)[0] * len(self._value) if show else self._value

    def _variable_changed(self, name):
        value = self._options["textvariable"]._value
        text = str(value)
        if text != self._value:
            self._value = text
            self._cursor, self._marked = min(self._cursor, len(text)), None
        app.dirty = True

    def _set(self, text, cursor, kind=-1, index=-1, piece=""):
        """Changes the text, if the validation of the program accepts it."""
        if not self._valid(text, kind, index, piece, "key"):
            command = self._options["invalidcommand"]
            if command:
                self._call_checked(command, text, kind, index, piece, "key")
            return False
        self._value, self._cursor, self._marked = text, max(0, min(cursor, len(text))), None
        variable = self._options["textvariable"]
        if variable and str(variable._value) != text:
            variable.set(text)
        app.dirty = True
        return True

    def _valid(self, text, kind, index, piece, reason):
        command = self._options["validatecommand"]
        if not command or self._options["validate"] not in (reason, "all") or getattr(self, "_validating", False):
            return True
        self._validating = True
        try:
            return self._call_checked(command, text, kind, index, piece, reason) not in (False, 0, None)
        finally:
            self._validating = False

    def _call_checked(self, command, text, kind, index, piece, reason):
        action, *words = command if isinstance(command, (tuple, list)) else (command,)
        values = {"%P": text, "%s": self._value, "%S": piece, "%d": str(kind), "%i": str(index), "%V": reason, "%v": self._options["validate"], "%W": str(self)}
        return app.call(action, *(values.get(word, word) for word in words))

    def index(self, index):
        if isinstance(index, (int, float)):
            return max(0, min(int(index), len(self._value)))
        index = str(index)
        if index.startswith("@"):
            return self._index_at(int(index[1:]))
        if index in ("sel.first", "sel.last"):
            if not self._marked:
                raise TclError(f"selection isn't in widget {self}")
            return self._marked[index == "sel.last"]
        if index in ("end", "insert", "anchor"):
            return len(self._value) if index == "end" else self._cursor
        if index.lstrip("-").isdigit():
            return max(0, min(int(index), len(self._value)))
        raise TclError(f'bad entry index "{index}"')

    def get(self):
        return self._value

    def insert(self, index, string):
        if self._disabled() or self._options["state"] == "readonly":
            return
        at, string = self.index(index), str(string)
        self._set(self._value[:at] + string + self._value[at:], self._cursor + len(string) if self._cursor >= at else self._cursor, 1, at, string)

    def delete(self, first, last=None):
        if self._disabled() or self._options["state"] == "readonly":
            return
        start = self.index(first)
        end = start + 1 if last is None else self.index(last)
        if end > start:
            cursor = self._cursor - max(0, min(self._cursor, end) - start) if self._cursor > start else self._cursor
            self._set(self._value[:start] + self._value[end:], cursor, 0, start, self._value[start:end])

    def icursor(self, index):
        self._cursor, app.dirty = self.index(index), True

    def select_range(self, start, end):
        start, end = self.index(start), self.index(end)
        self._marked, app.dirty = (start, end) if end > start else None, True

    selection_range = select_range

    def select_clear(self):
        self._marked, app.dirty = None, True

    selection_clear = select_clear

    def select_present(self):
        return bool(self._marked)

    selection_present = select_present

    def selection_get(self, **_):
        if not self._marked:
            raise TclError('PRIMARY selection doesn\'t exist or form "STRING" not defined')
        return self._value[slice(*self._marked)]

    def xview(self, *args):
        if not args:
            return 0.0, 1.0

    def xview_moveto(self, fraction):
        pass

    def _natural(self):
        font, edge = face(self._options["font"]), 2 * (self._border + self._ring)
        width = whole(self._options["width"])
        return math.ceil((width * font.width("0") if width > 0 else font.width(self._shown_text())) + edge + 2), font.line + edge + 2

    def _start(self):
        """Where the text begins, inside the widget."""
        font, edge = face(self._options["font"]), self._border + self._ring + 1
        text, room = self._shown_text(), self._width - 2 * (self._border + self._ring + 1)
        width, cursor = font.width(text), font.width(text[:self._cursor])
        if width <= room - 2:
            self._first = 0
            return edge + {"left": 0, "center": (room - width) / 2, "right": room - width - 2}[self._options["justify"]]
        self._first = max(0, min(self._first, width - room + 2))
        if cursor < self._first:
            self._first = cursor
        elif cursor > self._first + room - 2:
            self._first = cursor - room + 2
        return edge - self._first

    def _index_at(self, x):
        font, text, x = face(self._options["font"]), self._shown_text(), x - self._start()
        return next((i for i in range(len(text)) if font.width(text[:i]) + font.width(text[i]) / 2 > x), len(text))

    def _draw(self, items, x, y, clip):
        state = self._options["state"]
        background = self._color({"disabled": "disabledbackground", "readonly": "readonlybackground"}.get(state, "background"))
        inside = self._draw_frame(items, x, y, clip, background)
        if inside is None:
            return
        font, text, left = face(self._options["font"]), self._shown_text(), x + self._start()
        top, key = y + (self._height - font.line) / 2, self._serial
        if self._marked:
            start, end = (font.width(text[:i]) for i in self._marked)
            items.append(((key, "selected"), ["rectangle", inside, left + start, top, end - start, font.line, self._color("selectbackground"), None, 0, 0, None]))
        ink = self._color("disabledforeground" if state == "disabled" else "foreground")
        if text:
            items.append(((key, "text"), ["text", inside, left, top + font.ascent, text, font.css, ink, 0, font.underline]))
        if app.focus is self and state == "normal":
            items.append(((key, "cursor"), ["rectangle", inside, left + font.width(text[:self._cursor]), top, 1.5, font.line, self._color("insertbackground"), None, 0, 0, None]))

    def _on_ButtonPress(self, event):
        if event.num == 1:
            self.focus_set()
            self._cursor = self._from = self._index_at(event.x)
            self._marked = (0, len(self._value)) if getattr(event, "times", 1) >= 2 and self._value else None
            app.dirty = True

    def _on_Motion(self, event):
        if event.state & 0x100 and app.focus is self:
            self._cursor = self._index_at(event.x)
            first, last = sorted((getattr(self, "_from", self._cursor), self._cursor))
            self._marked, app.dirty = (first, last) if last > first else None, True

    def _on_FocusOut(self, event):
        app.dirty = True

    def _on_KeyPress(self, event):
        key, control, shift = event.keysym, event.state & 4, event.state & 1
        if key in ("Tab", "ISO_Left_Tab"):
            other = self._next_focus(-1 if shift else 1)
            other.focus_set()
            if isinstance(other, Entry):
                other.select_range(0, "end")
            return "break"
        if key in ("Left", "Right", "Home", "End"):
            old = self._cursor
            self._cursor = {"Left": max(0, old - 1), "Right": min(len(self._value), old + 1), "Home": 0, "End": len(self._value)}[key]
            if shift:
                start = (self._marked[1] if self._marked[0] == old else self._marked[0]) if self._marked else old
                first, last = sorted((start, self._cursor))
                self._marked = (first, last) if last > first else None
            else:
                self._marked = None
            app.dirty = True
        elif control and key.lower() == "a":
            self.select_range(0, "end")
        elif control and key.lower() in ("c", "x") and self._marked:
            app.clipboard = self.selection_get()
            if key.lower() == "x":
                self.delete(*self._marked)
        elif control and key.lower() == "v":
            self._type(app.clipboard)
        elif key in ("BackSpace", "Delete"):
            if self._marked:
                self.delete(*self._marked)
            elif key == "Delete":
                self.delete(self._cursor)
            elif self._cursor:
                self.delete(self._cursor - 1)
        elif event.char and event.char.isprintable() and not control:
            self._type(event.char)

    def _type(self, text):
        if self._disabled() or self._options["state"] == "readonly":
            return
        if self._marked:
            start, end = self._marked
            self._set(self._value[:start] + text + self._value[end:], start + len(text), 1, start, text)
        else:
            self.insert(self._cursor, text)


class Spinbox(Entry):
    _class_name = "Spinbox"
    DEFAULTS = {**Entry.DEFAULTS, "from": 0.0, "to": 0.0, "increment": 1.0, "values": "", "command": "", "wrap": 0, "format": "", "buttonbackground": BACKGROUND,
                "buttoncursor": "", "buttondownrelief": "raised", "buttonuprelief": "raised", "repeatdelay": 400, "repeatinterval": 100, "activebackground": "#ececec"}

    def __init__(self, master=None, cnf=None, **options):
        super().__init__(master, cnf, **options)
        if not self._value:
            values = self._options["values"]
            first = values[0] if values else self._shown_number(float(self._options["from"])) if float(self._options["to"]) > float(self._options["from"]) else ""
            self._value = str(first)
            if self._options["textvariable"]:
                self._options["textvariable"].set(self._value)

    def _shown_number(self, value):
        if self._options["format"]:
            return self._options["format"] % value
        places = max(len(str(self._options[name]).partition(".")[2].rstrip("0")) for name in ("increment", "from"))
        return f"{value:.{places}f}"

    def _natural(self):
        width, height = super()._natural()
        return width + 18, height

    def invoke(self, element):
        values, step = self._options["values"], 1 if element == "buttonup" else -1
        if values:
            values = [str(value) for value in (values.split() if isinstance(values, str) else values)]
            place = (values.index(self._value) if self._value in values else -1) + step
            place = place % len(values) if boolean(self._options["wrap"]) else max(0, min(place, len(values) - 1))
            text = values[place]
        else:
            low, high = float(self._options["from"]), float(self._options["to"])
            try:
                value = float(self._value) + step * float(self._options["increment"])
            except ValueError:
                value = low
            if boolean(self._options["wrap"]):
                value = low if value > high else high if value < low else value
            text = self._shown_number(max(low, min(value, high)))
        state, self._options["state"] = self._options["state"], "normal"
        self._set(text, len(text))
        self._options["state"] = state
        command = self._options["command"]
        if command:
            app.call(*(command if isinstance(command, tuple) else (command,)))

    def _on_ButtonPress(self, event):
        if event.x > self._width - 20 and not self._disabled():
            return self.invoke("buttonup" if event.y < self._height / 2 else "buttondown")
        super()._on_ButtonPress(event)

    def _on_KeyPress(self, event):
        if event.keysym in ("Up", "Down"):
            return self.invoke("buttonup" if event.keysym == "Up" else "buttondown")
        return super()._on_KeyPress(event)

    def _draw(self, items, x, y, clip):
        super()._draw(items, x, y, clip)
        edge = self._border + self._ring
        left, top, height = x + self._width - edge - 17, y + edge, (self._height - 2 * edge) / 2
        for number, tip in ((0, -1), (1, 1)):
            self._box(items, left, top + number * height, 17, height, clip, BACKGROUND, "raised", 1, f"button{number}")
            middle = top + (number + 0.5) * height
            items.append(((self._serial, "arrow", number), ["path", clip, [left + 5, middle - 2 * tip, left + 12, middle - 2 * tip, left + 8.5, middle + 2 * tip], True, False, "#000000", None, 0]))


# ---------------------------------------------------------------------- Scale and Scrollbar

class Scale(Widget):
    _class_name = "Scale"
    DEFAULTS = {**COMMON, **FOCUS, "borderwidth": 1, "activebackground": "#ececec", "font": "TkDefaultFont", "foreground": "#000000", "from": 0.0, "to": 100.0,
                "resolution": 1.0, "orient": "vertical", "length": 100, "width": 15, "sliderlength": 30, "sliderrelief": "raised", "showvalue": 1, "label": "",
                "tickinterval": 0.0, "digits": 0, "bigincrement": 0.0, "troughcolor": "#b3b3b3", "command": "", "variable": "", "state": "normal", "repeatdelay": 300,
                "repeatinterval": 100}

    def _create(self):
        self._value, self._drag = 0.0, None

    def _interactive(self):
        return True

    def _takes_focus(self):
        return True

    def _changed(self, options):
        if self._options["variable"] and "variable" in options:
            return
        self._value = self._rounded(self._value)

    def _variable_changed(self, name):
        try:
            self._value = float(self._options["variable"]._value)
        except (TypeError, ValueError):
            pass
        app.dirty = True

    @property
    def _across(self):
        return str(self._options["orient"]).startswith("h")

    def _rounded(self, value):
        low, high, step = float(self._options["from"]), float(self._options["to"]), float(self._options["resolution"])
        if step > 0:
            value = low + round((value - low) / step) * step
        value = max(min(low, high), min(value, max(low, high)))
        return round(value, 10)

    def _shown(self, value):
        step, digits = float(self._options["resolution"]), int(self._options["digits"])
        if digits:
            return f"{value:.{max(0, digits - len(str(int(abs(value)))))}f}"
        places = len(f"{step:.6f}".rstrip("0").partition(".")[2]) if step > 0 else 2
        return f"{value:.{places}f}"

    def get(self):
        value = self._value
        step = float(self._options["resolution"])
        return int(value) if step == int(step) and value == int(value) and step > 0 and not self._options["digits"] else float(value)

    def set(self, value):
        self._change(float(value), call=False)

    def _change(self, value, call=True):
        value = self._rounded(value)
        if value != self._value:
            self._value = value
            variable = self._options["variable"]
            if variable:
                variable.set(int(value) if value == int(value) and isinstance(variable, _base.IntVar) else self.get())
            if self._options["command"]:      # also when the program changes the value, as in Tk
                app.call(self._options["command"], self._shown(value))
        app.dirty = True

    def _extra(self):
        """Space for the label, the value and the numbers of the ticks."""
        font = face(self._options["font"])
        ticks = float(self._options["tickinterval"] or 0)
        if self._across:
            return (font.line if self._options["label"] else 0) + (font.line if boolean(self._options["showvalue"]) else 0), font.line if ticks else 0
        widest = max(font.width(self._shown(float(self._options[name]))) for name in ("from", "to"))
        return (widest + 6 if boolean(self._options["showvalue"]) else 0) + (widest + 6 if ticks else 0), font.width(str(self._options["label"])) + 6 if self._options["label"] else 0

    def _natural(self):
        before, after = self._extra()
        thick, edge = whole(self._options["width"]) + 2 * self._border, 2 * self._ring
        long = whole(self._options["length"])
        return (long + edge, math.ceil(before + thick + after + edge)) if self._across else (math.ceil(before + thick + after + edge), long + edge)

    def _track(self):
        """(start, length) where the middle of the button moves."""
        edge, slider = self._ring + self._border, whole(self._options["sliderlength"])
        return edge + slider / 2, max(1, (self._width if self._across else self._height) - 2 * edge - slider)

    def coords(self, value=None):
        value = self._value if value is None else value
        low, high = float(self._options["from"]), float(self._options["to"])
        start, length = self._track()
        place = start + (length * (value - low) / (high - low) if high != low else 0)
        before = self._extra()[0] + self._ring + whole(self._options["width"]) / 2
        return (int(place), int(before)) if self._across else (int(before), int(place))

    def _value_at(self, place):
        start, length = self._track()
        low, high = float(self._options["from"]), float(self._options["to"])
        return low + (place - start) / length * (high - low)

    def identify(self, x, y):
        return "slider" if abs((x if self._across else y) - self.coords()[0 if self._across else 1]) <= whole(self._options["sliderlength"]) / 2 else "trough1"

    def _on_ButtonPress(self, event):
        if event.num != 1:
            return
        self.focus_set()
        along = event.x if self._across else event.y
        middle = self.coords()[0 if self._across else 1]
        if abs(along - middle) <= whole(self._options["sliderlength"]) / 2 + 2:
            self._drag = along - middle
        else:
            self._drag = 0      # goes to where it was touched, which is easier on phones
            self._change(self._value_at(along))

    def _on_Motion(self, event):
        if self._drag is not None and event.state & 0x100:
            self._change(self._value_at((event.x if self._across else event.y) - self._drag))

    def _on_ButtonRelease(self, event):
        self._drag = None

    def _on_KeyPress(self, event):
        step = float(self._options["resolution"]) or 1
        low, high = float(self._options["from"]), float(self._options["to"])
        direction = {"Left": -1, "Up": -1, "Right": 1, "Down": 1}.get(event.keysym)
        if direction:
            self._change(self._value + direction * step * (1 if high >= low else -1))
        elif event.keysym in ("Home", "End"):
            self._change(low if event.keysym == "Home" else high)

    def _draw(self, items, x, y, clip):
        inside = self._draw_frame(items, x, y, clip, relief="flat")
        if inside is None:
            return
        font, ink, key, ring = face(self._options["font"]), self._color("foreground"), self._serial, self._ring
        before, _ = self._extra()
        thick, slider = whole(self._options["width"]) + 2 * self._border, whole(self._options["sliderlength"])
        place = self.coords()[0 if self._across else 1]
        write = lambda name, left, top, text: items.append(((key, name), ["text", clip, round(left), round(top + font.ascent), text, font.css, ink, 0, False]))
        text, ticks = self._shown(self._value), float(self._options["tickinterval"] or 0)
        low, high = float(self._options["from"]), float(self._options["to"])
        marks = [low + i * ticks * (1 if high > low else -1) for i in range(int(abs(high - low) / abs(ticks)) + 1)] if ticks else []
        if self._across:
            if self._options["label"]:
                write("label", x + ring + 2, y + ring, str(self._options["label"]))
            if boolean(self._options["showvalue"]):
                half = font.width(text) / 2
                write("value", max(x, min(x + place - half, x + self._width - 2 * half)), y + ring + before - font.line, text)
            self._box(items, x + ring, y + ring + before, self._width - 2 * ring, thick, clip, self._color("troughcolor"), "sunken", self._border, "track")
            self._box(items, x + place - slider / 2, y + ring + before + self._border, slider, thick - 2 * self._border, clip, self._color("background"), "raised", 2, "slider")
            for mark in marks:
                shown = self._shown(mark)
                write(f"tick{mark}", max(x, min(x + self.coords(mark)[0] - font.width(shown) / 2, x + self._width - font.width(shown))), y + ring + before + thick, shown)
        else:
            if self._options["label"]:
                write("label", x + ring + before + thick + 4, y + ring, str(self._options["label"]))
            if boolean(self._options["showvalue"]):
                write("value", x + ring + before - font.width(text) - 4, y + place - font.line / 2, text)
            self._box(items, x + ring + before, y + ring, thick, self._height - 2 * ring, clip, self._color("troughcolor"), "sunken", self._border, "track")
            self._box(items, x + ring + before + self._border, y + place - slider / 2, thick - 2 * self._border, slider, clip, self._color("background"), "raised", 2, "slider")
            for mark in marks:
                write(f"tick{mark}", x + ring, y + self.coords(mark)[1] - font.line / 2, self._shown(mark))


class Scrollbar(Widget):
    _class_name = "Scrollbar"
    DEFAULTS = {**COMMON, **FOCUS, "highlightthickness": 0, "borderwidth": 1, "relief": "sunken", "orient": "vertical", "width": 11, "command": "", "troughcolor": "#b3b3b3",
                "activebackground": "#ececec", "activerelief": "raised", "elementborderwidth": -1, "jump": 0, "repeatdelay": 300, "repeatinterval": 100}

    def _create(self):
        self._part, self._drag = (0.0, 1.0), None

    def _interactive(self):
        return False

    @property
    def _across(self):
        return str(self._options["orient"]).startswith("h")

    def _natural(self):
        thick = whole(self._options["width"]) + 2 * self._border
        return (60, thick) if self._across else (thick, 60)

    def set(self, first, last):
        part = max(0.0, float(first)), min(1.0, float(last))
        if part != self._part:
            self._part, app.dirty = part, True

    def get(self):
        return self._part

    def _slider(self):
        """(start, size) of the button, in pixels."""
        length = (self._width if self._across else self._height) - 2 * self._border
        first, last = self._part
        size = max(18, (last - first) * length)
        return self._border + min(first * length, max(0, length - size)), min(size, length)

    def _tell(self, *words):
        if self._options["command"]:
            app.call(self._options["command"], *words)

    def _on_ButtonPress(self, event):
        along, (start, size) = event.x if self._across else event.y, self._slider()
        if start <= along <= start + size:
            self._drag = along, self._part[0]
        else:
            self._tell("scroll", -1 if along < start else 1, "pages")

    def _on_Motion(self, event):
        if self._drag and event.state & 0x100:
            along, first = self._drag
            length = (self._width if self._across else self._height) - 2 * self._border
            self._tell("moveto", str(max(0.0, min(1.0, first + ((event.x if self._across else event.y) - along) / max(1, length)))))

    def _on_ButtonRelease(self, event):
        self._drag = None

    def _on_MouseWheel(self, event):
        self._tell("scroll", -1 if event.delta > 0 else 1, "units")

    def _draw(self, items, x, y, clip):
        self._draw_frame(items, x, y, clip, self._color("troughcolor"))
        start, size = self._slider()
        border, thick = self._border, (self._height if self._across else self._width) - 2 * self._border
        place = (x + start, y + border, size, thick) if self._across else (x + border, y + start, thick, size)
        self._box(items, *place, clip, self._color("activebackground" if app.pointed is self else "background"), "raised", 1, "slider")


class Scrolled(Widget):
    """The vertical movement of Listbox and Text, in lines."""

    def _tell_scroll(self):
        for name, view in (("yscrollcommand", self.yview), ("xscrollcommand", self.xview)):
            command = self._options.get(name)
            if command:
                now = view()
                if self.__dict__.get("_told" + name) != now:
                    self.__dict__["_told" + name] = now
                    app.call(command, *map(str, now))

    def _resized(self):
        self._tell_scroll()

    def xview(self, *args):
        return (0.0, 1.0) if not args else None

    def xview_moveto(self, fraction):
        pass

    xview_scroll = lambda self, number, what: None

    def yview_moveto(self, fraction):
        self.yview("moveto", fraction)

    def yview_scroll(self, number, what):
        self.yview("scroll", number, what)

    def _on_MouseWheel(self, event):
        self.yview("scroll", -3 if event.delta > 0 else 3, "units")


# ---------------------------------------------------------------------- Listbox

class Listbox(Scrolled):
    _class_name = "Listbox"
    DEFAULTS = {**COMMON, **FOCUS, "background": "#ffffff", "borderwidth": 1, "relief": "sunken", "font": "TkDefaultFont", "foreground": "#000000", "height": 10, "width": 20,
                "selectbackground": HIGHLIGHT, "selectborderwidth": 0, "selectforeground": "#ffffff", "selectmode": "browse", "activestyle": "none",
                "exportselection": 1, "listvariable": "", "state": "normal", "disabledforeground": "#a3a3a3", "justify": "left", "setgrid": 0, "xscrollcommand": "", "yscrollcommand": ""}

    def _create(self):
        self._items, self._chosen, self._colors, self._top, self._active, self._anchor = [], set(), {}, 0, 0, 0

    def _interactive(self):
        return True

    def _takes_focus(self):
        return True

    def _variable_changed(self, name):
        value = self._options["listvariable"]._value
        if isinstance(value, str):
            value = [a or b for a, b in re.findall(r"\{([^}]*)\}|(\S+)", value)] if not value.startswith("(") else list(eval(value, {}))  # str() of a tuple
        self._items = [str(item) for item in value]
        self._chosen = {i for i in self._chosen if i < len(self._items)}
        app.dirty = True

    def _save(self):
        if self._options["listvariable"]:
            self._options["listvariable"]._value = tuple(self._items)
        app.dirty = True
        self._see_scroll()

    def _see_scroll(self):
        self._top = max(0, min(self._top, len(self._items) - self._rows_shown()))
        self._tell_scroll()

    def _rows_shown(self):
        return max(1, int((self._height - 2 * (self._border + self._ring)) // (face(self._options["font"]).line + 1))) if self._mapped else whole(self._options["height"])

    def index(self, index):
        if isinstance(index, tuple):        # box.get(box.curselection())
            index = index[0] if index else ""
        text = str(index)
        if text == "end":
            return len(self._items)
        if text in ("active", "anchor"):
            return self._active if text == "active" else self._anchor
        if text.startswith("@"):
            return self.nearest(int(text.split(",")[1]))
        try:
            return int(index)
        except ValueError:
            raise TclError(f'bad listbox index "{index}": must be active, anchor, end, @x,y, or a number') from None

    def _range(self, first, last):
        start = self.index(first) if str(first) != "end" else len(self._items) - 1
        end = start if last is None else len(self._items) - 1 if str(last) == "end" else self.index(last)
        return range(max(0, start), min(end, len(self._items) - 1) + 1)

    def insert(self, index, *elements):
        at = max(0, min(self.index(index), len(self._items)))
        elements = [" ".join(map(str, one)) if isinstance(one, (tuple, list)) else str(one) for one in elements]
        self._items[at:at] = elements
        self._chosen = {i + len(elements) if i >= at else i for i in self._chosen}
        self._colors = {i + len(elements) if i >= at else i: value for i, value in self._colors.items()}
        self._save()

    def delete(self, first, last=None):
        gone = self._range(first, last)
        if gone:
            del self._items[gone.start:gone.stop]
            self._chosen = {i - len(gone) if i >= gone.stop else i for i in self._chosen if i not in gone}
            self._colors = {i - len(gone) if i >= gone.stop else i: value for i, value in self._colors.items() if i not in gone}
            self._save()

    def get(self, first, last=None):
        found = [self._items[i] for i in self._range(first, last)]
        return tuple(found) if last is not None else found[0] if found else ""

    def size(self):
        return len(self._items)

    def curselection(self):
        return tuple(sorted(self._chosen))

    def nearest(self, y):
        line = face(self._options["font"]).line + 1
        return max(0, min(self._top + int((y - self._border - self._ring) // line), len(self._items) - 1))

    def selection_set(self, first, last=None):
        self._chosen |= set(self._range(first, last))
        app.dirty = True

    def selection_clear(self, first, last=None):
        self._chosen -= set(self._range(first, last))
        app.dirty = True

    def selection_includes(self, index):
        return self.index(index) in self._chosen

    def selection_anchor(self, index):
        self._anchor = self.index(index)

    select_set, select_clear, select_includes, select_anchor = selection_set, selection_clear, selection_includes, selection_anchor

    def activate(self, index):
        self._active = self.index(index)

    def see(self, index):
        index, shown = min(self.index(index), len(self._items) - 1), self._rows_shown()
        if index < self._top:
            self._top = index
        elif index >= self._top + shown:
            self._top = index - shown + 1
        app.dirty = True
        self._see_scroll()

    def itemconfigure(self, index, cnf=None, **options):
        self._colors.setdefault(self._range(index, None).start, {}).update({self._full(name): value for name, value in {**(cnf or {}), **options}.items()})
        app.dirty = True

    itemconfig = itemconfigure

    def itemcget(self, index, option):
        return self._colors.get(self.index(index), {}).get(self._full(option), "")

    def bbox(self, index):
        line, place = face(self._options["font"]).line + 1, self.index(index) - self._top
        return (self._border + self._ring, self._border + self._ring + place * line, self._width, line) if 0 <= place < self._rows_shown() else None

    def yview(self, *args):
        count, shown = max(1, len(self._items)), self._rows_shown()
        if not args:
            return self._top / count, min(1.0, (self._top + shown) / count)
        if args[0] == "moveto":
            self._top = round(float(args[1]) * count)
        elif args[0] == "scroll":
            self._top += int(args[1]) * (max(1, shown - 1) if str(args[2]).startswith("page") else 1)
        else:
            self._top = self.index(args[0])
        app.dirty = True
        self._see_scroll()

    def _natural(self):
        font, edge = face(self._options["font"]), 2 * (self._border + self._ring)
        width, height = whole(self._options["width"]), whole(self._options["height"])
        wide = width * font.width("0") if width > 0 else max(map(font.width, self._items), default=20)
        return math.ceil(wide + edge + 4), (height if height > 0 else len(self._items)) * (font.line + 1) + edge

    def _choose(self, index, event=None):
        if not self._items:
            return
        mode, state = str(self._options["selectmode"]), event.state if event else 0
        if mode == "multiple":
            self._chosen ^= {index}
        elif mode == "extended" and state & 1:
            self._chosen = set(range(min(self._anchor, index), max(self._anchor, index) + 1))
        elif mode == "extended" and state & 4:
            self._chosen ^= {index}
            self._anchor = index
        else:
            self._chosen, self._anchor = {index}, index
        self._active, app.dirty = index, True
        self.event_generate("<<ListboxSelect>>")

    def _on_ButtonPress(self, event):
        if event.num == 1:
            self.focus_set()
            self._choose(self.nearest(event.y), event)

    def _on_Motion(self, event):
        if event.state & 0x100 and self._items and str(self._options["selectmode"]) in ("browse", "extended"):
            index, old = self.nearest(event.y), set(self._chosen)
            self._chosen = {index} if self._options["selectmode"] == "browse" else set(range(min(self._anchor, index), max(self._anchor, index) + 1))
            if self._chosen != old:
                self._active = index
                self.see(index)
                self.event_generate("<<ListboxSelect>>")

    def _on_KeyPress(self, event):
        step = {"Up": -1, "Down": 1}.get(event.keysym)
        if step and self._items:
            index = max(0, min(self._active + step, len(self._items) - 1))
            if str(self._options["selectmode"]) in ("browse", "extended", "single"):
                self._choose(index)
            self._active = index
            self.see(index)
        elif event.keysym == "space":
            self._choose(self._active, event)

    def _draw(self, items, x, y, clip):
        inside = self._draw_frame(items, x, y, clip)
        if inside is None:
            return
        font, edge, key = face(self._options["font"]), self._border + self._ring, self._serial
        line = font.line + 1
        for row, index in enumerate(range(self._top, min(len(self._items), self._top + self._rows_shown() + 1))):
            chosen, own, top = index in self._chosen, self._colors.get(index, {}), y + edge + row * line
            background = own.get("selectbackground") or self._options["selectbackground"] if chosen else own.get("background")
            if background:
                items.append(((key, "row", row), ["rectangle", inside, x + edge, top, self._width - 2 * edge, line, color(background), None, 0, 0, None]))
            ink = (own.get("selectforeground") or self._options["selectforeground"]) if chosen else own.get("foreground") or self._options["disabledforeground" if self._disabled() else "foreground"]
            text = self._items[index]
            left = {"left": 2, "center": (self._width - 2 * edge - font.width(text)) / 2, "right": self._width - 2 * edge - font.width(text) - 2}[self._options["justify"]]
            if text:
                items.append(((key, "text", row), ["text", inside, x + edge + left, top + font.ascent, text, font.css, color(ink), 0, font.underline]))


# ---------------------------------------------------------------------- Text

class Text(Scrolled):
    _class_name = "Text"
    _takes_text = True
    DEFAULTS = {**COMMON, **FOCUS, "background": "#ffffff", "borderwidth": 1, "relief": "sunken", "cursor": "xterm", "font": "TkFixedFont", "foreground": "#000000",
                "height": 24, "width": 80, "padx": 1, "pady": 1, "wrap": "char", "state": "normal", "exportselection": 1, "insertbackground": "#000000", "insertborderwidth": 0,
                "insertofftime": 300, "insertontime": 600, "insertwidth": 2, "selectbackground": HIGHLIGHT, "selectborderwidth": 0, "selectforeground": "#ffffff",
                "spacing1": 0, "spacing2": 0, "spacing3": 0, "tabs": "", "undo": 0, "autoseparators": 1, "maxundo": 0, "setgrid": 0, "blockcursor": 0, "inactiveselectbackground": "",
                "xscrollcommand": "", "yscrollcommand": "", "startline": "", "endline": "", "tabstyle": "tabular", "insertunfocussed": "none"}

    def _create(self):
        self._content, self._marks, self._tag_ranges, self._tag_options, self._tag_bindings = "", {"insert": 0, "current": 0}, {}, {}, {}
        self._embedded, self._undone, self._redone, self._modified, self._top, self._rows_made = {}, [], [], False, 0, None

    def _interactive(self):
        return True

    def _takes_focus(self):
        return True

    # Places in the text: an index such as "2.0" becomes a number of characters

    def _at(self, index):
        text = str(index).strip()
        match = re.match(r"@(-?\d+),(-?\d+)|(\d+)\.(end|-?\d+)|[\w.#!-]+?(?=\s*[+-]\s*\d|\s|$)", text)
        if not match:
            raise TclError(f'bad text index "{index}"')
        base, rest, content = match[0], text[match.end():], self._content
        if match[1] is not None:
            at = self._index_at(int(match[1]), int(match[2]))
        elif match[3] is not None:
            line, start = int(match[3]), 0
            for _ in range(line - 1):
                found = content.find("\n", start)
                if found < 0:
                    start = None
                    break
                start = found + 1
            if start is None:
                at = len(content) + 1
            elif line < 1:
                at = 0
            else:
                end = content.find("\n", start)
                end = len(content) if end < 0 else end
                at = end if match[4] == "end" else min(start + max(0, int(match[4])), end)
        elif base == "end":
            at = len(content) + 1
        elif base in self._marks:
            at = self._marks[base]
        elif base.endswith((".first", ".last")):
            ranges = self._tag_ranges.get(base.rsplit(".", 1)[0])
            if not ranges:
                raise TclError(f"text doesn't contain any characters tagged with \"{base.rsplit('.', 1)[0]}\"")
            at = ranges[0][0] if base.endswith(".first") else ranges[-1][1]
        else:
            place = next((place for place, one in self._embedded.items() if str(one) == base), None)
            if place is None:
                raise TclError(f'bad text index "{index}"')
            at = place
        for sign, number, unit, word in re.findall(r"([+-])\s*(\d+)\s*([a-z]*)|(linestart|lineend|wordstart|wordend)", rest):
            if word:
                clean = min(at, len(content))
                if word == "linestart":
                    at = content.rfind("\n", 0, clean) + 1
                elif word == "lineend":
                    found = content.find("\n", clean)
                    at = len(content) if found < 0 else found
                else:
                    step = -1 if word == "wordstart" else 1
                    at = clean
                    is_word = lambda i: 0 <= i < len(content) and (content[i].isalnum() or content[i] == "_")
                    if step < 0:
                        while is_word(at) and is_word(at - 1):
                            at -= 1
                    else:
                        at += 0 if is_word(at) else 1
                        while is_word(at):
                            at += 1
            elif unit.startswith("l"):
                line, column = self._line_column(at)
                at = self._at(f"{max(1, line + int(sign + number))}.{column}")
            else:
                at += int(sign + number)
        return max(0, min(at, len(content) + 1))

    def _line_column(self, at):
        if at > len(self._content):
            return self._content.count("\n") + 2, 0
        return self._content.count("\n", 0, at) + 1, at - (self._content.rfind("\n", 0, at) + 1)

    def index(self, index):
        return "{}.{}".format(*self._line_column(self._at(index)))

    def compare(self, first, operator, second):
        a, b = self._at(first), self._at(second)
        return {"<": a < b, "<=": a <= b, "==": a == b, ">=": a >= b, ">": a > b, "!=": a != b}[operator]

    def count(self, first, last, *options, **_):
        return abs(self._at(last) - self._at(first)) or None

    # Contents

    def get(self, first, last=None):
        start = self._at(first)
        end = start + 1 if last is None else self._at(last)
        return (self._content + "\n")[start:end].replace("\ufffc", "")

    def insert(self, index, chars, *args):
        if self._disabled():
            return
        chars = str(chars)
        at = min(self._at(index), len(self._content))
        tags = args[0] if args else None
        self._replace(at, at, chars)
        if tags is None:
            names = [name for name, ranges in self._tag_ranges.items() if any(a < at < b for a, b in ranges)]   # inside the text of a tag
        else:
            names = tags.split() if isinstance(tags, str) else list(tags)
            for name in self._tag_ranges:       # the tags around it do not include it
                if name not in names and name != "sel":
                    self.tag_remove(name, f"1.0+{at}c", f"1.0+{at + len(chars)}c")
        for name in list(self._tag_ranges):
            if name in names:
                self.tag_add(name, at, at + len(chars), numbers=True)
        for name in names:
            self.tag_add(name, at, at + len(chars), numbers=True)
        if len(args) > 1:       # more pairs of text and tags
            self.insert(f"1.0+{at + len(chars)}c", *args[1:])

    def delete(self, first, last=None):
        if self._disabled():
            return
        start = self._at(first)
        end = start + 1 if last is None else self._at(last)
        self._replace(start, min(end, len(self._content)), "")

    def replace(self, first, last, chars, *args):
        at = self._at(first)
        self.delete(first, last)
        self.insert(f"1.0+{at}c", chars, *args)

    def _replace(self, start, end, chars, remember=True):
        if end < start or (start == end and not chars):
            return
        if remember and boolean(self._options["undo"]):
            self._undone.append((start, start + len(chars), self._content[start:end]))
            self._redone.clear()
        self._content = self._content[:start] + chars + self._content[end:]
        grown = len(chars) - (end - start)

        for name, place in self._marks.items():
            self._marks[name] = place if place < start else (start + len(chars) if place <= end else place + grown)
        for name, ranges in self._tag_ranges.items():
            changed = []
            for a, b in ranges:
                a = a if a < start else a + grown if a >= end else start + len(chars)
                b = b if b <= start else b + grown if b >= end else start
                if b > a:
                    changed.append((a, b))
            self._tag_ranges[name] = changed
        self._embedded = {(place if place < start else place + grown): one for place, one in self._embedded.items() if place < start or place >= end}
        if not self._modified:
            self._modified = True
            self.event_generate("<<Modified>>")
        self._rows_made, app.dirty = None, True
        self._tell_scroll()

    def edit_modified(self, value=None):
        if value is None:
            return self._modified
        self._modified = boolean(value)

    def _step(self, source, target):
        if not source:
            raise TclError("nothing to undo" if source is self._undone else "nothing to redo")
        start, end, text = source.pop()
        target.append((start, start + len(text), self._content[start:end]))
        self._replace(start, end, text, remember=False)
        self._marks["insert"] = start + len(text)

    def edit_undo(self):
        self._step(self._undone, self._redone)

    def edit_redo(self):
        self._step(self._redone, self._undone)

    def edit_reset(self):
        self._undone.clear()
        self._redone.clear()

    def edit_separator(self):
        pass

    def search(self, pattern, index, stopindex=None, forwards=None, backwards=None, exact=None, regexp=None, nocase=None, count=None, elide=None):
        expression = re.compile(pattern if regexp else re.escape(pattern), (re.I if nocase else 0) | re.M)
        start, content = min(self._at(index), len(self._content)), self._content
        stop = self._at(stopindex) if stopindex is not None else None
        if backwards:
            found = [match for match in expression.finditer(content) if match.end() <= start and (stop is None or match.start() >= stop)]
            match = found[-1] if found else None
        else:
            match = expression.search(content, start, min(stop, len(content))) if stop is not None else expression.search(content, start) or expression.search(content, 0, start)
        if not match:
            return ""
        if count is not None:
            count.set(match.end() - match.start())
        return "{}.{}".format(*self._line_column(match.start()))

    # Marks

    def mark_set(self, name, index):
        self._marks[name] = min(self._at(index), len(self._content))
        app.dirty = True

    def mark_unset(self, *names):
        for name in names:
            if name not in ("insert", "current"):
                self._marks.pop(name, None)

    def mark_names(self):
        return tuple(self._marks)

    def mark_gravity(self, name, direction=None):
        return "right"

    # Tags

    def tag_add(self, name, first, *args, numbers=False):
        places = [first, *args]
        if not numbers:
            places = [self._at(place) for place in places]
        ranges = list(self._tag_ranges.get(name, ()))
        self._tag_options.setdefault(name, {})
        for start, end in zip(places[::2], places[1::2] if len(places) > 1 else [places[0] + 1]):
            if end > start:
                ranges.append((start, end))
        joined = []
        for start, end in sorted(ranges):
            if joined and start <= joined[-1][1]:
                joined[-1] = joined[-1][0], max(end, joined[-1][1])
            else:
                joined.append((start, end))
        self._tag_ranges[name] = joined
        app.dirty = True

    def tag_remove(self, name, first, last=None):
        start = self._at(first)
        end = start + 1 if last is None else self._at(last)
        self._tag_ranges[name] = [piece for a, b in self._tag_ranges.get(name, ()) for piece in ((a, min(b, start)), (max(a, end), b)) if piece[1] > piece[0]]
        app.dirty = True

    def tag_configure(self, name, cnf=None, **options):
        own = self._tag_options.setdefault(name, {})
        if isinstance(cnf, str):
            return cnf, "", "", "", own.get(self._full(cnf), "")
        for option, value in {**(cnf or {}), **options}.items():
            own[self._full(option)] = self._check(self._full(option), value)
        self._rows_made, app.dirty = None, True

    tag_config = tag_configure

    def tag_cget(self, name, option):
        return self._tag_options.get(name, {}).get(self._full(option), "")

    def tag_names(self, index=None):
        if index is None:
            return tuple(dict.fromkeys(["sel", *self._tag_options]))
        at = self._at(index)
        return tuple(name for name, ranges in self._tag_ranges.items() if any(a <= at < b for a, b in ranges))

    def tag_ranges(self, name):
        return tuple("{}.{}".format(*self._line_column(place)) for pair_ in self._tag_ranges.get(name, ()) for place in pair_)

    def tag_nextrange(self, name, first, last=None):
        start = self._at(first)
        found = next(((a, b) for a, b in self._tag_ranges.get(name, ()) if a >= start and (last is None or a < self._at(last))), None)
        return tuple("{}.{}".format(*self._line_column(place)) for place in found) if found else ()

    def tag_delete(self, *names):
        for name in names:
            self._tag_options.pop(name, None)
            self._tag_ranges.pop(name, None)
        self._rows_made, app.dirty = None, True

    def _order_tag(self, name, last):
        if name in self._tag_options:
            options = self._tag_options.pop(name)
            self._tag_options = {**self._tag_options, name: options} if last else {name: options, **self._tag_options}
        app.dirty = True

    def tag_raise(self, name, above=None):
        self._order_tag(name, True)

    def tag_lower(self, name, below=None):
        self._order_tag(name, False)

    def tag_bind(self, name, sequence, func, add=None):
        self._tag_options.setdefault(name, {})
        return self._bind_to(self._tag_bindings.setdefault(name, {}), sequence, func, add)

    def tag_unbind(self, name, sequence, funcid=None):
        self._tag_bindings.get(name, {}).pop(_base.parse_sequence(sequence), None)

    # Widgets and images inside the text

    def window_create(self, index, cnf=None, **options):
        widget = options.get("window") or (cnf or {}).get("window") or options["create"]()
        at = min(self._at(index), len(self._content))
        self._replace(at, at, "\ufffc")
        self._embedded[at] = widget
        widget._manager, widget._place_options = "text", {"in": self}

    def image_create(self, index, cnf=None, **options):
        at = min(self._at(index), len(self._content))
        self._replace(at, at, "\ufffc")
        self._embedded[at] = image_named(options.get("image") or (cnf or {}).get("image"))

    # Layout: rows as wide as the widget

    def _style(self, at):
        """The options of the tags at one character; the last tag wins."""
        options = {}
        for name, own in self._tag_options.items():
            if name != "sel" and any(a <= at < b for a, b in self._tag_ranges.get(name, ())):
                options.update({option: value for option, value in own.items() if value != ""})
        return options

    def _pieces(self, start, end):
        """Parts of a line where the style does not change: (start, end, options)."""
        cuts = {start, end}
        for name in self._tag_options:
            for a, b in self._tag_ranges.get(name, ()):
                cuts |= {place for place in (a, b) if start < place < end}
        cuts |= {place for one in self._embedded for place in (one, one + 1) if start < place < end}
        cuts = sorted(cuts)
        return [(a, b, self._style(a)) for a, b in zip(cuts, cuts[1:])]

    def _text_rows(self):
        """All rows: {"start", "end", "height", "ascent", "parts": [(x, start, end, options, font)]}."""
        limit = self._width - 2 * (self._border + self._ring + self._pads("padx"))
        key = self._content, limit, str(self._options["font"]), str(self._options["wrap"]), repr(self._tag_ranges) if self._tag_options else ""
        if self._rows_made and self._rows_made[0] == key:
            return self._rows_made[1]
        rows, base, mode, start = [], face(self._options["font"]), str(self._options["wrap"]), 0
        for line in self._content.split("\n"):
            end = start + len(line)
            pieces = self._pieces(start, end) if line else [(start, start, self._style(start))]
            first = pieces[0][2]
            row, x = [], whole(first.get("lmargin1", 0))
            row_start = start

            def close(until):
                fonts = [part[4] for part in row] or [face(first.get("font") or base)]
                high = max([font.line for font in fonts] + [self._embedded_size(place)[1] for place in self._embedded if row_start <= place < until])
                rows.append({"start": row_start, "end": until, "height": high + whole(self._options["spacing1"] or 0) + whole(self._options["spacing3"] or 0),
                             "ascent": max(font.ascent for font in fonts), "parts": list(row), "width": x, "justify": first.get("justify", "left")})

            for a, b, options in pieces:
                font = face(options.get("font") or base)
                if a in self._embedded:
                    wide = self._embedded_size(a)[0]
                    if mode != "none" and x + wide > limit and row:
                        close(a)
                        row, x, row_start = [], 0, a
                    row.append((x, a, b, options, font))
                    x += wide
                    continue
                while a < b:
                    text = self._content[a:b].replace("\t", "        ") if "\t" in self._content[a:b] else self._content[a:b]
                    width = font.width(text)
                    if mode == "none" or x + width <= limit:
                        row.append((x, a, b, options, font))
                        x += width
                        break
                    low, high = 0, b - a
                    while low < high:       # how many characters fit
                        middle = (low + high + 1) // 2
                        low, high = (middle, high) if x + font.width(self._content[a:a + middle]) <= limit else (low, middle - 1)
                    cut = a + low
                    if mode == "word":
                        space = self._content.rfind(" ", row_start, cut + 1)
                        if space >= a:
                            cut = space + 1
                        elif row and low < b - a and space >= row_start:
                            cut = a
                    if cut <= a and not row:
                        cut = a + 1
                    if cut > a:
                        row.append((x, a, cut, options, font))
                    close(cut)
                    row, x, row_start, a = [], whole(first.get("lmargin2", 0)), cut, cut
            close(end)
            start = end + 1
        self._rows_made = key, rows
        return rows

    def _embedded_size(self, at):
        one = self._embedded[at]
        return one._request() if isinstance(one, Widget) else (one.width(), one.height())

    def _space_y(self):
        return self._height - 2 * (self._border + self._ring + self._pads("pady"))

    def _row_left(self, row):
        extra = self._width - 2 * (self._border + self._ring + self._pads("padx")) - row["width"]
        return {"center": extra / 2, "right": extra}.get(row["justify"], 0) if extra > 0 else 0

    def _fix_top(self):
        rows = self._text_rows()
        room, last = self._space_y(), len(rows)
        while last and room >= rows[last - 1]["height"]:
            last -= 1
            room -= rows[last]["height"]
        self._top = max(0, min(self._top, last))
        return rows

    def yview(self, *args):
        rows = self._fix_top()
        total = sum(row["height"] for row in rows) or 1
        if not args:
            before = sum(row["height"] for row in rows[:self._top])
            return before / total, min(1.0, (before + self._space_y()) / total)
        if args[0] == "moveto":
            wanted, self._top = float(args[1]) * total, 0
            while self._top < len(rows) and wanted >= rows[self._top]["height"] / 2:
                wanted -= rows[self._top]["height"]
                self._top += 1
        elif args[0] == "scroll":
            page = max(1, self._space_y() // face(self._options["font"]).line - 1)
            self._top += int(args[1]) * (page if str(args[2]).startswith("page") else 1)
        else:
            self.see(args[0])
        self._fix_top()
        app.dirty = True
        self._tell_scroll()

    def _row_of(self, at):
        rows = self._text_rows()
        return next((number for number in range(len(rows) - 1, -1, -1) if rows[number]["start"] <= at), 0)

    def see(self, index):
        app.arrange()
        rows, number = self._text_rows(), self._row_of(min(self._at(index), len(self._content)))
        if number < self._top:
            self._top = number
        else:
            while self._top < number and sum(row["height"] for row in rows[self._top:number + 1]) > self._space_y():
                self._top += 1
        app.dirty = True
        self._tell_scroll()

    def _x_of(self, row, at):
        x = row["parts"][-1][0] if row["parts"] else 0
        for left, a, b, options, font in row["parts"]:
            if a <= at <= b:
                x = left + (self._embedded_size(a)[0] if a in self._embedded and at > a else font.width(self._content[a:at].replace("\t", "        ")))
        return x + self._row_left(row)

    def _index_at(self, x, y):
        rows, top = self._fix_top(), self._border + self._ring + self._pads("pady")
        x -= self._border + self._ring + self._pads("padx")
        row = rows[-1]
        for one in rows[self._top:]:
            if y < top + one["height"]:
                row = one
                break
            top += one["height"]
        for at in range(row["start"], row["end"]):
            if (self._x_of(row, at) + self._x_of(row, at + 1)) / 2 > x:
                return at
        return row["end"]

    def bbox(self, index):
        at, rows = self._at(index), self._fix_top()
        number = self._row_of(at)
        if number < self._top:
            return None
        edge = self._border + self._ring
        top = edge + self._pads("pady") + sum(row["height"] for row in rows[self._top:number])
        left = self._x_of(rows[number], at)
        return int(edge + self._pads("padx") + left), int(top), int(self._x_of(rows[number], min(at + 1, rows[number]["end"])) - left), int(rows[number]["height"])

    def dlineinfo(self, index):
        box = self.bbox(index)
        return (*box, face(self._options["font"]).ascent) if box else None

    def _natural(self):
        font, edge = face(self._options["font"]), 2 * (self._border + self._ring)
        return math.ceil(whole(self._options["width"]) * font.width("0") + edge + 2 * self._pads("padx")), whole(self._options["height"]) * font.line + edge + 2 * self._pads("pady")

    def _request(self):
        return self._natural()

    def _arrange(self):
        pass

    def _draw(self, items, x, y, clip):
        inside = self._draw_frame(items, x, y, clip)
        if inside is None:
            return
        rows, key, edge = self._fix_top(), self._serial, self._border + self._ring
        left, top, bottom = x + edge + self._pads("padx"), y + edge + self._pads("pady"), y + self._height - edge
        selected, cursor = self._tag_ranges.get("sel", ()), self._marks["insert"]
        choice = {"background": self._options["selectbackground"], "foreground": self._options["selectforeground"], **self._tag_options.get("sel", {})}
        for widget in self._embedded.values():
            if isinstance(widget, Widget):
                widget._mapped = False
        for number in range(self._top, len(rows)):
            row = rows[number]
            if top >= bottom:
                break
            shift = left + self._row_left(row)
            for part, (x_part, a, b, options, font) in enumerate(row["parts"]):
                if a in self._embedded:
                    one, (wide, high) = self._embedded[a], self._embedded_size(a)
                    if isinstance(one, Widget):
                        one._resize(shift + x_part - x, top - y, wide, high)
                        one._arrange()
                    else:
                        items.append(((key, "image", number, part), ["image", inside, shift + x_part, top, wide, high, one._source()]))
                    continue
                cuts = sorted({a, b, *(place for pair_ in selected for place in pair_ if a < place < b)})
                for piece, (start, end) in enumerate(zip(cuts, cuts[1:])):
                    text = self._content[start:end].replace("\t", "        ")
                    chosen = any(first <= start < last for first, last in selected)
                    place = shift + x_part + (font.width(self._content[a:start].replace("\t", "        ")) if start > a else 0)
                    background = choice["background"] if chosen else options.get("background")
                    if background:
                        items.append(((key, "back", number, part, piece), ["rectangle", inside, place, top, font.width(text), row["height"], color(background), None, 0, 0, None]))
                    ink = choice["foreground"] if chosen else options.get("foreground") or self._options["foreground"]
                    base = top + row["ascent"] + whole(self._options["spacing1"] or 0)
                    if text.strip():
                        items.append(((key, "text", number, part, piece), ["text", inside, round(place, 1), base, text, font.css, color(ink), 0, font.underline or bool(options.get("underline"))]))
                    if options.get("overstrike"):
                        items.append(((key, "strike", number, part, piece), ["rectangle", inside, place, base - font.ascent * 0.3, font.width(text), 1, color(ink), None, 0, 0, None]))
            if app.focus is self and not self._disabled() and row["start"] <= cursor <= row["end"] and (cursor < row["end"] or number + 1 == len(rows) or rows[number + 1]["start"] > cursor):
                items.append(((key, "cursor"), ["rectangle", inside, left + self._x_of(row, cursor), top, 1.5, row["height"], self._color("insertbackground"), None, 0, 0, None]))
            top += row["height"]

    # Events

    def _tag_event(self, kind, event, detail=None):
        at = self._index_at(event.x, event.y)
        self._marks["current"] = at
        for name in reversed(list(self._tag_bindings)):
            if any(a <= at < b for a, b in self._tag_ranges.get(name, ())):
                action = _base.best_binding(self._tag_bindings[name], kind, detail, event.state, getattr(event, "times", 1), app.history)
                if action:
                    app.run_all(action, event)

    def _on_ButtonPress(self, event):
        if event.num == 1:
            self.focus_set()
            at = self._index_at(event.x, event.y)
            self._marks["insert"] = self._from = at
            times = getattr(event, "times", 1)
            self._tag_ranges["sel"] = []
            if times == 2:
                self.tag_add("sel", f"1.0+{at}c wordstart", f"1.0+{at}c wordend")
            elif times >= 3:
                self.tag_add("sel", f"1.0+{at}c linestart", f"1.0+{at}c lineend")
            app.dirty = True
        self._tag_event("ButtonPress", event, event.num)

    def _on_ButtonRelease(self, event):
        self._tag_event("ButtonRelease", event, event.num)

    def _on_Motion(self, event):
        if event.state & 0x100 and app.focus is self:
            self._select_to(self._index_at(event.x, event.y))
        elif self._tag_bindings:
            at = self._index_at(event.x, event.y)
            inside = {name for name in self._tag_bindings if any(a <= at < b for a, b in self._tag_ranges.get(name, ()))}
            before, self._tags_inside = self.__dict__.get("_tags_inside", set()), inside
            for names, kind in ((before - inside, "Leave"), (inside - before, "Enter"), (inside, "Motion")):
                for name in names:
                    action = _base.best_binding(self._tag_bindings[name], kind, None, event.state, 1, app.history)
                    if action:
                        app.run_all(action, event)

    def _select_to(self, at):
        start = self.__dict__.get("_from", self._marks["insert"])
        self._tag_ranges["sel"] = [(min(start, at), max(start, at))] if at != start else []
        self._marks["insert"], app.dirty = at, True

    def _on_KeyPress(self, event):
        key, control, shift, cursor = event.keysym, event.state & 4, event.state & 1, self._marks["insert"]
        chosen = self._tag_ranges.get("sel")
        if key in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next"):
            rows, number = self._text_rows(), self._row_of(cursor)
            if key in ("Left", "Right"):
                at = max(0, min(cursor + (1 if key == "Right" else -1), len(self._content)))
            elif key in ("Home", "End"):
                at = (0 if key == "Home" else len(self._content)) if control else rows[number]["start"] if key == "Home" else rows[number]["end"]
            else:
                wanted = max(0, min(number + {"Up": -1, "Down": 1, "Prior": -10, "Next": 10}[key], len(rows) - 1))
                x, row = self._x_of(rows[number], cursor), rows[wanted]
                at = next((i for i in range(row["start"], row["end"]) if (self._x_of(row, i) + self._x_of(row, i + 1)) / 2 > x), row["end"])
            if shift:
                if not chosen:
                    self._from = cursor
                self._select_to(at)
            else:
                self._tag_ranges["sel"], self._marks["insert"] = [], at
            self.see("insert")
        elif control:
            low = key.lower()
            if low == "a":
                self._tag_ranges["sel"] = [(0, len(self._content))]
            elif low in ("c", "x") and chosen:
                app.clipboard = self.get("sel.first", "sel.last")
                if low == "x":
                    self.delete("sel.first", "sel.last")
            elif low == "v":
                self._type(app.clipboard)
            elif low in ("z", "y"):
                try:
                    (self.edit_undo if low == "z" else self.edit_redo)()
                except TclError:
                    pass
            app.dirty = True
        elif key in ("BackSpace", "Delete"):
            if chosen:
                self.delete("sel.first", "sel.last")
            elif key == "Delete":
                self.delete("insert")
            elif cursor:
                self.delete("insert-1c")
            self.see("insert")
        elif key == "Return" or key == "KP_Enter":
            self._type("\n")
        elif key == "Tab":
            self._type("\t")
            return "break"
        elif event.char and event.char.isprintable():
            self._type(event.char)

    def _type(self, text):
        if self._tag_ranges.get("sel"):
            self.delete("sel.first", "sel.last")
        self.insert("insert", text)
        self.see("insert")


# ---------------------------------------------------------------------- Menus

class Menu(Widget):
    _class_name = "Menu"
    DEFAULTS = {**COMMON, "borderwidth": 1, "relief": "raised", "activebackground": HIGHLIGHT, "activeforeground": "#ffffff", "activeborderwidth": 0, "disabledforeground": "#a3a3a3",
                "font": "TkMenuFont", "foreground": "#000000", "postcommand": "", "selectcolor": "#000000", "takefocus": 0, "tearoff": 1, "tearoffcommand": "", "title": "", "type": "normal"}
    _window = None

    def _create(self):
        self._entries, self._panel = [], None

    # What is in it

    def add(self, kind, cnf=None, **options):
        self.insert("end", kind, cnf, **options)

    def insert(self, index, kind, cnf=None, **options):
        entry = {"kind": kind, "label": "", "command": "", "state": "normal", "accelerator": "", "menu": None, "variable": None, "value": None, "onvalue": 1, "offvalue": 0}
        entry.update({self._full(name): value for name, value in {**(cnf or {}), **options}.items()})
        if kind == "radiobutton" and entry["value"] is None:
            entry["value"] = entry["label"]
        if kind == "checkbutton" and not entry["variable"]:
            entry["variable"] = _base.IntVar(self, 0)
        self._entries.insert(len(self._entries) if index == "end" else self.index(index), entry)
        app.dirty = app.layout = True

    def add_command(self, cnf=None, **options):
        self.add("command", cnf, **options)

    def add_cascade(self, cnf=None, **options):
        self.add("cascade", cnf, **options)

    def add_checkbutton(self, cnf=None, **options):
        self.add("checkbutton", cnf, **options)

    def add_radiobutton(self, cnf=None, **options):
        self.add("radiobutton", cnf, **options)

    def add_separator(self, cnf=None, **options):
        self.add("separator", cnf, **options)

    def insert_command(self, index, cnf=None, **options):
        self.insert(index, "command", cnf, **options)

    def insert_separator(self, index, cnf=None, **options):
        self.insert(index, "separator", cnf, **options)

    def insert_cascade(self, index, cnf=None, **options):
        self.insert(index, "cascade", cnf, **options)

    def _offset(self):
        return 1 if boolean(self._options["tearoff"]) else 0

    def index(self, index):
        """The place in the list. The programs count from 1 if the menu has the line to tear it off."""
        if isinstance(index, int):
            return max(0, index - self._offset())
        if index in ("end", "last"):
            return len(self._entries) - 1
        return next((number for number, entry in enumerate(self._entries) if entry["label"] == index), None)

    def delete(self, first, last=None):
        start = self.index(first)
        end = start if last is None else self.index(last)
        if start is not None and end is not None:
            del self._entries[start:end + 1]
        app.dirty = app.layout = True

    def entryconfigure(self, index, cnf=None, **options):
        place = self.index(index)
        if place is None or place >= len(self._entries):
            raise TclError(f'bad menu entry index "{index}"')
        self._entries[place].update({self._full(name): value for name, value in {**(cnf or {}), **options}.items()})
        app.dirty = True

    entryconfig = entryconfigure

    def entrycget(self, index, option):
        return self._entries[self.index(index)].get(self._full(option), "")

    def type(self, index):
        return self._entries[self.index(index)]["kind"]

    def invoke(self, index):
        self._run(self._entries[self.index(index)])

    def _run(self, entry):
        if entry["state"] == "disabled":
            return
        if entry["kind"] == "checkbutton":
            on = str(entry["variable"]._value) in (str(entry["onvalue"]), "True")
            entry["variable"].set(entry["offvalue"] if on else entry["onvalue"])
        elif entry["kind"] == "radiobutton" and entry["variable"]:
            entry["variable"].set(entry["value"])
        if entry["command"]:
            app.call(entry["command"])

    # As a list that opens

    def post(self, x, y, _before=None):
        if self._options["postcommand"]:
            app.call(self._options["postcommand"])
        self.unpost()
        self._panel = Panel(self, x, y, _before)
        app.layout = app.dirty = True

    tk_popup = post

    def unpost(self):
        if self._panel is not None:
            self._panel._dismiss()

    # As the bar of a window

    def _bar_height(self):
        return face(self._options["font"]).line + 8

    def _bar_places(self):
        font, x, found = face(self._options["font"]), 4, []
        for entry in self._entries:
            if entry["kind"] != "separator":
                width = font.width(str(entry["label"])) + 16
                found.append((x, width, entry))
                x += width
        return found

    def _draw_bar(self, items, x, y, width):
        font, key, height = face(self._options["font"]), self._serial, self._bar_height()
        self._x, self._y, self._width, self._height, self._mapped = x, y, width, height, True
        clip = x, y, width, height
        items.append(((key, "bar"), ["rectangle", clip, x, y, width, height, self._color("background"), None, 0, 0, None]))
        for number, (left, wide, entry) in enumerate(self._bar_places()):
            menu = entry["menu"]
            opened = menu is not None and menu._panel is not None
            if opened:
                items.append(((key, "open", number), ["rectangle", clip, x + left, y, wide, height, self._color("activebackground"), None, 0, 0, None]))
            ink = "disabledforeground" if entry["state"] == "disabled" else "activeforeground" if opened else "foreground"
            items.append(((key, "label", number), ["text", clip, x + left + 8, y + 4 + font.ascent, str(entry["label"]), font.css, self._color(ink), 0, False]))

    def _place(self):
        return (self._window._x, self._window._y) if self._window is not None else super()._place()

    def winfo_toplevel(self):
        return self._window if self._window is not None else super().winfo_toplevel()

    def _on_ButtonPress(self, event):
        for left, wide, entry in self._bar_places():
            if left <= event.x < left + wide and entry["state"] != "disabled":
                if entry["kind"] == "cascade" and entry["menu"] is not None:
                    entry["menu"].post(self._window._x + left, self._window._y + self._bar_height())
                else:
                    self._run(entry)

    def _on_Motion(self, event):
        if any(entry["menu"] is not None and entry["menu"]._panel for _, _, entry in self._bar_places()):
            for left, wide, entry in self._bar_places():
                menu = entry["menu"]
                if left <= event.x < left + wide and menu is not None and menu._panel is None:
                    for window in [window for window in app.windows if window._is_menu]:
                        window._dismiss()
                    menu.post(self._window._x + left, self._window._y + self._bar_height())


class Panel(_base.Window):
    """An open menu, above everything."""
    _class_name = "Menu"
    _is_menu = _above_modal = True

    def __init__(self, menu, x, y, before):
        self._menu, self._before, self._over = menu, before, None
        root = app.default_root or app.windows[0]._root()
        self._set_up_window(root, {}, "", True)
        self._protocols = {"menu": None}
        self._font = face(menu._options["font"])
        widths = [self._font.width(str(entry["label"])) + (self._font.width(str(entry["accelerator"])) + 24 if entry["accelerator"] else 0) for entry in menu._entries]
        self._fixed = math.ceil(max(widths, default=60) + 56), sum(self._row(entry) for entry in menu._entries) + 4
        first = app.windows[0]
        self._wanted_place = max(0, min(int(x), max(first._width, 100) - self._fixed[0])), int(y)
        if before is not None and self._wanted_place[0] < before._x + before._width - 10:
            self._wanted_place = max(0, before._x - self._fixed[0] + 4), int(y)

    def _row(self, entry):
        return 7 if entry["kind"] == "separator" else self._font.line + 6

    def _leads_to(self, other):
        while other is not None:
            if other is self:
                return True
            other = other._before
        return False

    def _dismiss(self):
        self._menu._panel = None
        for window in [window for window in app.windows if window._is_menu and window._before is self]:
            window._dismiss()
        self.destroy()

    def _entry_at(self, y):
        top = 2
        for entry in self._menu._entries:
            if top <= y < top + self._row(entry):
                return entry, top
            top += self._row(entry)
        return None, 0

    def _on_Motion(self, event):
        entry, top = self._entry_at(event.y) if 0 <= event.x < self._width else (None, 0)
        if entry is self._over:
            return
        self._over, app.dirty = entry, True
        for window in [window for window in app.windows if window._is_menu and window._before is self]:
            window._dismiss()
        if entry and entry["kind"] == "cascade" and entry["menu"] is not None and entry["state"] != "disabled":
            entry["menu"].post(self._x + self._width - 4, self._y + top, self)

    def _on_Leave(self, event):
        app.dirty = True

    def _on_ButtonRelease(self, event):
        entry, _ = self._entry_at(event.y) if 0 <= event.x < self._width else (None, 0)
        if entry is None or entry["kind"] in ("separator", "cascade") or entry["state"] == "disabled":
            return
        first = self
        while first._before is not None:
            first = first._before
        first._dismiss()
        self._menu._run(entry)

    def _on_ButtonPress(self, event):
        self._over = None
        self._on_Motion(event)

    def _draw(self, items, x, y, clip):
        menu, font, key = self._menu, self._font, self._serial
        self._box(items, x, y, self._width, self._height, clip, menu._color("background"), "raised", 1)
        top = y + 2
        for number, entry in enumerate(menu._entries):
            height = self._row(entry)
            if entry["kind"] == "separator":
                items.append(((key, "line", number), ["rectangle", clip, x + 4, top + 3, self._width - 8, 1, "#9a9a9a", None, 0, 0, None]))
            else:
                over, disabled = entry is self._over and entry["state"] != "disabled", entry["state"] == "disabled"
                if over:
                    items.append(((key, "over", number), ["rectangle", clip, x + 2, top, self._width - 4, height, menu._color("activebackground"), None, 0, 0, None]))
                ink = menu._color("disabledforeground" if disabled else "activeforeground" if over else "foreground")
                write = lambda name, left, text: items.append(((key, name, number), ["text", clip, round(left), top + 3 + font.ascent, text, font.css, ink, 0, False]))
                write("label", x + 26, str(entry["label"]))
                if entry["accelerator"]:
                    write("keys", x + self._width - 14 - font.width(str(entry["accelerator"])), str(entry["accelerator"]))
                if entry["kind"] == "cascade":
                    write("more", x + self._width - 18, "▸")
                variable = entry["variable"]
                if variable and ((entry["kind"] == "checkbutton" and str(variable._value) in (str(entry["onvalue"]), "True")) or
                                 (entry["kind"] == "radiobutton" and str(variable._value) == str(entry["value"]))):
                    write("mark", x + 9, "✓" if entry["kind"] == "checkbutton" else "•")
            top += height


class Menubutton(Pressed):
    _class_name = "Menubutton"
    DEFAULTS = {**WRITTEN, "borderwidth": 1, "padx": 6, "pady": 4, "menu": "", "direction": "below", "indicatoron": 0}

    def _natural(self):
        width, height = super()._natural()
        return width + (18 if boolean(self._options["indicatoron"]) else 0), height

    def _on_ButtonPress(self, event):
        menu = self._options["menu"]
        if menu and event.num == 1:
            opened = menu._panel is not None
            x, y = self._place()
            if not opened:
                menu.post(x, y + self._height)

    def _on_ButtonRelease(self, event):
        pass

    def invoke(self):
        x, y = self._place()
        self._options["menu"].post(x, y + self._height)

    def _draw_content(self, items, x, y, clip, ink):
        super()._draw_content(items, x, y, clip, ink)
        if boolean(self._options["indicatoron"]):
            left, middle = x + self._width - 20, y + self._height / 2
            items.append(((self._serial, "arrow"), ["path", clip, [left, middle - 2, left + 9, middle - 2, left + 4.5, middle + 3], True, False, ink, None, 0]))


class OptionMenu(Menubutton):
    def __init__(self, master, variable, value, *values, **options):
        command = options.pop("command", None)
        super().__init__(master, textvariable=variable, indicatoron=1, relief="raised", borderwidth=2, anchor="w", **options)
        self.widgetName = "tk_optionMenu"
        menu = self["menu"] = Menu(self, name="menu", tearoff=0)
        self.menuname = str(menu)

        def choose(chosen):
            variable.set(chosen)
            if command:
                command(chosen)
        for one in (value, *values):
            menu.add_command(label=one, command=lambda one=one: choose(one))

    def __getitem__(self, name):
        return self._options["menu"] if name == "menu" else super().__getitem__(name)


class PanedWindow(Widget):
    _class_name = "Panedwindow"
    DEFAULTS = {**COMMON, "borderwidth": 1, "orient": "horizontal", "width": "", "height": "", "sashwidth": 3, "sashpad": 0, "sashrelief": "flat", "showhandle": 0, "handlesize": 8,
                "handlepad": 8, "opaqueresize": 1, "sashcursor": "", "proxybackground": "", "proxyborderwidth": 2, "proxyrelief": "flat"}

    def _create(self):
        self._panes, self._sizes, self._drag = [], {}, None

    def _interactive(self):
        return True

    @property
    def _across(self):
        return str(self._options["orient"]).startswith("h")

    def add(self, child, **options):
        if child not in self._panes:
            self._panes.append(child)
        child._manager, child._place_options = "panedwindow", {"in": self, **options}
        size = options.get("width" if self._across else "height")
        if size:
            self._sizes[child] = whole(size)
        app.layout = True

    def remove(self, child):
        self._panes.remove(child)
        child._manager, child._mapped = None, False
        app.layout = True

    forget = remove

    def panes(self):
        return tuple(self._panes)

    def paneconfigure(self, child, cnf=None, **options):
        child._place_options.update(options)

    paneconfig = paneconfigure

    def _request(self):
        sizes = [child._request() for child in self._panes if child._alive]
        along = sum(self._sizes.get(child, child._request()[0 if self._across else 1]) for child in self._panes) + self._gap() * max(0, len(sizes) - 1)
        other = max((size[1 if self._across else 0] for size in sizes), default=1)
        width, height = (along, other) if self._across else (other, along)
        return whole(self._options["width"] or 0) or width, whole(self._options["height"] or 0) or height

    def _gap(self):
        return max(5, whole(self._options["sashwidth"]) + 2 * whole(self._options["sashpad"]))

    def _arrange(self):
        self._panes = [child for child in self._panes if child._alive]
        place, room = 0, self._width if self._across else self._height
        weights = [int(child._place_options.get("weight", 0)) for child in self._panes]
        wanted = [self._sizes.get(child, child._request()[0 if self._across else 1]) for child in self._panes]
        extra = room - sum(wanted) - self._gap() * max(0, len(wanted) - 1)
        if extra > 0 and any(weights) and not self._sizes:
            wanted = [size + extra * weight // sum(weights) for size, weight in zip(wanted, weights)]
        for number, child in enumerate(self._panes):
            size = room - place if number == len(self._panes) - 1 else min(wanted[number], room - place)
            child._resize(*((place, 0, size, self._height) if self._across else (0, place, self._width, size)))
            child._arrange()
            place += size + self._gap()

    def _on_ButtonPress(self, event):
        along, place = event.x if self._across else event.y, 0
        for child in self._panes[:-1]:
            place += child._width if self._across else child._height
            if place - 3 <= along <= place + self._gap() + 3:
                self._drag = child, along - (child._width if self._across else child._height)
            place += self._gap()

    def _on_Motion(self, event):
        if self._drag and event.state & 0x100:
            child, before = self._drag
            for one in self._panes[:-1]:
                self._sizes.setdefault(one, one._width if self._across else one._height)
            self._sizes[child] = max(10, (event.x if self._across else event.y) - before)
            app.layout = True

    def _on_ButtonRelease(self, event):
        self._drag = None

    def _draw(self, items, x, y, clip):
        self._draw_frame(items, x, y, clip)
