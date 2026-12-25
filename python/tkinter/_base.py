"""Windows of tkinter drawn in the page: events, options, layout and drawing. The widgets are in _widgets.py.

There is no Tcl here. Each widget knows how to draw itself as a list of simple items (texts, rectangles, paths,
pictures); after the events, only the items that changed go to the page. See web/drawing.js.
"""

import enum
import json
import re
import sys
import time
import traceback

import _page

TkVersion = TclVersion = 8.6
READABLE, WRITABLE, EXCEPTION = 2, 4, 8
BACKGROUND = "#d9d9d9"
TITLE_HEIGHT = 30


class TclError(Exception):
    pass


def missing(what):
    return TclError(f"o PyPAM 2 ainda não tem {what}")


class EventType(enum.StrEnum):
    KeyPress = "2"
    Key = KeyPress
    KeyRelease = "3"
    ButtonPress = "4"
    Button = ButtonPress
    ButtonRelease = "5"
    Motion = "6"
    Enter = "7"
    Leave = "8"
    FocusIn = "9"
    FocusOut = "10"
    Expose = "12"
    Visibility = "15"
    Destroy = "17"
    Unmap = "18"
    Map = "19"
    Configure = "22"
    Activate = "36"
    Deactivate = "37"
    MouseWheel = "38"
    VirtualEvent = "35"


class Event:
    num = keycode = char = keysym = keysym_num = width = height = "??"
    delta = state = x = y = x_root = y_root = time = serial = 0
    send_event = False
    widget = type = None

    def __repr__(self):
        shown = {name: value for name, value in self.__dict__.items() if value not in ("??", None) and name not in ("type", "widget")}
        return f"<{self.type.name} event{''.join(f' {name}={value!r}' for name, value in shown.items())}>"


# ---------------------------------------------------------------------- Colors

COLORS = {}


def _colors():
    names = ("aliceblue f0f8ff antiquewhite faebd7 aqua 00ffff aquamarine 7fffd4 azure f0ffff beige f5f5dc bisque ffe4c4 black 000000 blanchedalmond ffebcd "
             "blue 0000ff blueviolet 8a2be2 brown a52a2a burlywood deb887 cadetblue 5f9ea0 chartreuse 7fff00 chocolate d2691e coral ff7f50 cornflowerblue 6495ed "
             "cornsilk fff8dc crimson dc143c cyan 00ffff darkblue 00008b darkcyan 008b8b darkgoldenrod b8860b darkgray a9a9a9 darkgreen 006400 darkkhaki bdb76b "
             "darkmagenta 8b008b darkolivegreen 556b2f darkorange ff8c00 darkorchid 9932cc darkred 8b0000 darksalmon e9967a darkseagreen 8fbc8f darkslateblue 483d8b "
             "darkslategray 2f4f4f darkturquoise 00ced1 darkviolet 9400d3 deeppink ff1493 deepskyblue 00bfff dimgray 696969 dodgerblue 1e90ff firebrick b22222 "
             "floralwhite fffaf0 forestgreen 228b22 fuchsia ff00ff gainsboro dcdcdc ghostwhite f8f8ff gold ffd700 goldenrod daa520 gray bebebe green 008000 "
             "greenyellow adff2f honeydew f0fff0 hotpink ff69b4 indianred cd5c5c indigo 4b0082 ivory fffff0 khaki f0e68c lavender e6e6fa lavenderblush fff0f5 "
             "lawngreen 7cfc00 lemonchiffon fffacd lightblue add8e6 lightcoral f08080 lightcyan e0ffff lightgoldenrod eedd82 lightgoldenrodyellow fafad2 "
             "lightgray d3d3d3 lightgreen 90ee90 lightpink ffb6c1 lightsalmon ffa07a lightseagreen 20b2aa lightskyblue 87cefa lightslateblue 8470ff "
             "lightslategray 778899 lightsteelblue b0c4de lightyellow ffffe0 lime 00ff00 limegreen 32cd32 linen faf0e6 magenta ff00ff maroon b03060 "
             "mediumaquamarine 66cdaa mediumblue 0000cd mediumorchid ba55d3 mediumpurple 9370db mediumseagreen 3cb371 mediumslateblue 7b68ee mediumspringgreen "
             "00fa9a mediumturquoise 48d1cc mediumvioletred c71585 midnightblue 191970 mintcream f5fffa mistyrose ffe4e1 moccasin ffe4b5 navajowhite ffdead "
             "navy 000080 navyblue 000080 oldlace fdf5e6 olive 808000 olivedrab 6b8e23 orange ffa500 orangered ff4500 orchid da70d6 palegoldenrod eee8aa "
             "palegreen 98fb98 paleturquoise afeeee palevioletred db7093 papayawhip ffefd5 peachpuff ffdab9 peru cd853f pink ffc0cb plum dda0dd powderblue b0e0e6 "
             "purple a020f0 red ff0000 rosybrown bc8f8f royalblue 4169e1 saddlebrown 8b4513 salmon fa8072 sandybrown f4a460 seagreen 2e8b57 seashell fff5ee "
             "sienna a0522d silver c0c0c0 skyblue 87ceeb slateblue 6a5acd slategray 708090 snow fffafa springgreen 00ff7f steelblue 4682b4 tan d2b48c teal 008080 "
             "thistle d8bfd8 tomato ff6347 turquoise 40e0d0 violet ee82ee violetred d02090 wheat f5deb3 white ffffff whitesmoke f5f5f5 yellow ffff00 "
             "yellowgreen 9acd32 systembuttonface f0f0f0 systemwindow ffffff systemwindowtext 000000 systemhighlight 4a6984 systembuttontext 000000").split()
    COLORS.update(zip(names[::2], names[1::2]))
    # The numbered shades, such as red3 and gray50.
    bases = {"red": "ff0000", "green": "00ff00", "blue": "0000ff", "yellow": "ffff00", "cyan": "00ffff", "magenta": "ff00ff", "orange": "ffa500", "gold": "ffd700",
             "brown": "ff4040", "pink": "ffb5c5", "purple": "9b30ff", "steelblue": "63b8ff", "skyblue": "87ceff", "dodgerblue": "1e90ff", "deepskyblue": "00bfff",
             "springgreen": "00ff7f", "tomato": "ff6347", "coral": "ff7256", "orangered": "ff4500", "darkorange": "ff7f00", "chocolate": "ff7f24", "firebrick": "ff3030",
             "indianred": "ff6a6a", "salmon": "ff8c69", "khaki": "fff68f", "wheat": "ffe7ba", "tan": "ffa54f", "maroon": "ff34b3", "orchid": "ff83fa", "plum": "ffbbff",
             "violetred": "ff3e96", "deeppink": "ff1493", "hotpink": "ff6eb4", "royalblue": "4876ff", "slateblue": "836fff", "slategray": "c6e2ff", "turquoise": "00f5ff",
             "aquamarine": "7fffd4", "chartreuse": "7fff00", "olivedrab": "c0ff3e", "seagreen": "54ff9f", "palegreen": "9aff9a", "lightblue": "bfefff", "snow": "fffafa",
             "ivory": "fffff0", "bisque": "ffe4c4", "seashell": "fff5ee", "azure": "f0ffff", "honeydew": "f0fff0", "lightyellow": "ffffe0", "lightcyan": "e0ffff"}
    for name, value in bases.items():
        parts = [int(value[i:i + 2], 16) for i in (0, 2, 4)]
        for number, light in ((1, 1), (2, 0.932), (3, 0.804), (4, 0.545)):
            COLORS[f"{name}{number}"] = "".join(f"{round(part * light):02x}" for part in parts)
    for level in range(101):
        COLORS[f"gray{level}"] = f"{int(level * 255 / 100 + (0.4 if level in (50, 90) else 0.5)):02x}" * 3     # Tk's table is like this
    for name, value in list(COLORS.items()):
        if "gray" in name:
            COLORS[name.replace("gray", "grey")] = value


_colors()


def color(name):
    """The color as #rrggbb, or None for an empty one."""
    name = str(name)
    if not name:
        return None
    if name.startswith("#") and len(name) in (4, 7, 10, 13) and re.fullmatch("[0-9a-fA-F]+", name[1:]):
        size = (len(name) - 1) // 3
        parts = [name[1 + i * size:1 + (i + 1) * size] for i in range(3)]
        return "#" + "".join(part * 2 if size == 1 else part[:2] for part in parts).lower()
    value = COLORS.get(name.lower().replace(" ", ""))
    if value is None:
        raise TclError(f'unknown color name "{name}"' if not name.startswith("#") else f'invalid color name "{name}"')
    return "#" + value


def shade(value, light):
    """A lighter (above 1) or darker color, for the edges of buttons."""
    parts = [int(value[i:i + 2], 16) for i in (1, 3, 5)]
    if light > 1:
        parts = [min(255, int(part + (255 - part) * (light - 1))) for part in parts]
    return "#" + "".join(f"{int(part * min(light, 1)):02x}" for part in parts)


def pixels(value):
    """A distance: a number, or a text with a unit, such as "2c"."""
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    try:
        if text and text[-1] in "cimp":
            return float(text[:-1]) * {"c": 96 / 2.54, "i": 96, "m": 96 / 25.4, "p": 96 / 72}[text[-1]]
        return float(text or 0)
    except ValueError:
        raise TclError(f'bad screen distance "{value}"') from None


def whole(value):
    return round(pixels(value))


def boolean(value):
    if isinstance(value, str):
        if value.lower() in ("1", "true", "yes", "on"):
            return True
        if value.lower() in ("0", "false", "no", "off", ""):
            return False
        raise TclError(f'expected boolean value but got "{value}"')
    return bool(value)


# ---------------------------------------------------------------------- Fonts

FAMILIES = {"courier": "monospace", "courier new": "'Courier New', monospace", "consolas": "Consolas, monospace", "monospace": "monospace", "fixedsys": "monospace",
            "times": "'Times New Roman', serif", "times new roman": "'Times New Roman', serif", "georgia": "Georgia, serif", "serif": "serif",
            "arial": "Arial, Helvetica, sans-serif", "helvetica": "Helvetica, Arial, sans-serif", "verdana": "Verdana, sans-serif", "comic sans ms": "'Comic Sans MS', cursive"}
NAMED_FONTS = {"tkdefaultfont": ("sans-serif", 10), "tktextfont": ("sans-serif", 10), "tkfixedfont": ("monospace", 10), "tkmenufont": ("sans-serif", 10),
               "tkheadingfont": ("sans-serif", 10, "bold"), "tkcaptionfont": ("sans-serif", 12, "bold"), "tksmallcaptionfont": ("sans-serif", 9),
               "tkiconfont": ("sans-serif", 10), "tktooltipfont": ("sans-serif", 9)}
known_fonts = {}


class Face:
    """A font ready to use: what the browser calls it, and its measures."""

    def __init__(self, family, size, styles):
        self.family, self.size, self.styles = family, size, styles
        self.pixels = -size if size < 0 else (size or 10) * 96 / 72
        self.css = " ".join([*(("italic",) if "italic" in styles else ()), *(("bold",) if "bold" in styles else ()), f"{self.pixels:.4g}px",
                             FAMILIES.get(family.lower(), f"'{family}', sans-serif" if family not in ("sans-serif", "system-ui") else "sans-serif")])
        self.underline, self.overstrike = "underline" in styles, "overstrike" in styles
        self.ascent, self.descent = round(self.pixels * 0.93), round(self.pixels * 0.25)
        self.line = self.ascent + self.descent

    def width(self, text):
        return _page.measure(text, self.css) if text else 0


def face(font):
    if isinstance(font, Face):
        return font
    if hasattr(font, "_parts"):
        font = font._parts()
    if isinstance(font, str):
        found = known_fonts.get(font)
        if found is not None:
            return found if isinstance(found, Face) else face(found._parts())
        name = font
        if font.lower() in NAMED_FONTS:
            parts = NAMED_FONTS[font.lower()]
        elif match := re.fullmatch(r"\s*\{(.+?)\}\s*(.*)", font):
            parts = [match[1], *match[2].split()]
        else:
            parts = font.split() or ["sans-serif"]
            numbers = [i for i, part in enumerate(parts) if re.fullmatch(r"-?\d+", part)]
            if numbers:
                parts = [" ".join(parts[:numbers[0]]), *parts[numbers[0]:]]
        known_fonts[name] = made = face(tuple(parts))
        return made
    if not isinstance(font, (tuple, list)):
        raise TclError(f'font "{font}" doesn\'t exist')
    parts = list(font)
    family = str(parts[0]).strip("{}") if parts else "sans-serif"
    try:
        size = int(float(parts[1])) if len(parts) > 1 and parts[1] != "" else 10
    except ValueError:
        raise TclError(f'expected integer but got "{parts[1]}"') from None
    styles = frozenset(word for part in parts[2:] for word in (part if isinstance(part, (list, tuple)) else str(part).lower().split()))
    return Face(family, size, styles)


# ---------------------------------------------------------------------- Bindings

MODIFIERS = {"shift": 1, "lock": 2, "control": 4, "ctrl": 4, "alt": 8, "meta": 8, "option": 8, "command": 4, "mod1": 8, "m1": 8, "b1": 0x100, "button1": 0x100,
             "b2": 0x200, "button2": 0x200, "b3": 0x400, "button3": 0x400}
KINDS = {"keypress": "KeyPress", "key": "KeyPress", "keyrelease": "KeyRelease", "button": "ButtonPress", "buttonpress": "ButtonPress",
         "buttonrelease": "ButtonRelease", "motion": "Motion", "enter": "Enter", "leave": "Leave", "focusin": "FocusIn", "focusout": "FocusOut",
         "configure": "Configure", "destroy": "Destroy", "mousewheel": "MouseWheel", "map": "Map", "unmap": "Unmap", "expose": "Expose", "visibility": "Visibility",
         "activate": "Activate", "deactivate": "Deactivate"}
SYMBOLS = {" ": "space", "!": "exclam", '"': "quotedbl", "#": "numbersign", "$": "dollar", "%": "percent", "&": "ampersand", "'": "apostrophe", "(": "parenleft",
           ")": "parenright", "*": "asterisk", "+": "plus", ",": "comma", "-": "minus", ".": "period", "/": "slash", ":": "colon", ";": "semicolon", "<": "less",
           "=": "equal", ">": "greater", "?": "question", "@": "at", "[": "bracketleft", "\\": "backslash", "]": "bracketright", "^": "asciicircum", "_": "underscore",
           "`": "grave", "{": "braceleft", "|": "bar", "}": "braceright", "~": "asciitilde", "ç": "ccedilla", "Ç": "Ccedilla", "ArrowUp": "Up", "ArrowDown": "Down",
           "ArrowLeft": "Left", "ArrowRight": "Right", "Enter": "Return", "Backspace": "BackSpace", "PageUp": "Prior", "PageDown": "Next", "CapsLock": "Caps_Lock",
           "NumLock": "Num_Lock", "ContextMenu": "Menu", "AltGraph": "ISO_Level3_Shift"}
CHARS = {"Return": "\r", "BackSpace": "\x08", "Tab": "\t", "Escape": "\x1b", "Delete": "\x7f"}


BUTTONS = {"Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT", "space": "SPACE", "Return": "RETURN", "Escape": "ESCAPE", "Tab": "TAB",
           "BackSpace": "BACKSPACE", "Delete": "DELETE", "Prior": "PAGEUP", "Next": "PAGEDOWN", "Home": "HOME", "End": "END", "Shift_L": "LSHIFT",
           "Shift_R": "LSHIFT", "Control_L": "LCTRL", "Control_R": "LCTRL", "plus": "PLUS", "minus": "MINUS", "equal": "EQUALS", "comma": "COMMA", "period": "PERIOD"}


def key_name(keysym):
    """The name of the button of a key, or None."""
    if len(keysym) == 1 and keysym.isascii() and keysym.isalnum() or re.fullmatch(r"F\d+", keysym):
        return keysym
    return BUTTONS.get(keysym)


def parse_sequence(sequence):
    """Turns "<Control-Double-Button-1>" into (kind, detail, modifiers, times), one for each event of the sequence."""
    if not isinstance(sequence, str):
        raise TclError(f"bad event type or keysym {sequence!r}")
    found = []
    for virtual, inside, char in re.findall(r"<<([^<>]+)>>|<([^<>]+|<|>)>|(.)", sequence, re.S):
        if virtual:
            found.append(("Virtual", virtual, 0, 1))
        elif char:
            found.append(("KeyPress", SYMBOLS.get(char, char), 0, 1))
        else:
            parts = re.findall(r"[^-\s]+|(?<=-)-$|^-$", inside)
            modifiers, times, kind, detail = 0, 1, None, None
            for number, part in enumerate(parts):
                low = part.lower()
                last = number == len(parts) - 1
                if low in MODIFIERS and not (last and kind in ("KeyPress", "KeyRelease")):
                    modifiers |= MODIFIERS[low]
                elif low in ("double", "triple", "quadruple"):
                    times = {"double": 2, "triple": 3, "quadruple": 4}[low]
                elif low == "any":
                    pass
                elif kind is None and low in KINDS:
                    kind = KINDS[low]
                elif kind is None and part in "12345" and len(part) == 1:
                    kind, detail = "ButtonPress", int(part)
                elif kind in ("ButtonPress", "ButtonRelease") and part.isdigit():
                    detail = int(part)
                elif kind in (None, "KeyPress", "KeyRelease"):
                    if len(part) > 1 and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", part):
                        raise TclError(f'bad event type or keysym "{part}"')
                    kind, detail = kind or "KeyPress", SYMBOLS.get(part, part) if len(part) == 1 else part
                    if len(detail) > 1 and detail not in KEYSYMS and not re.fullmatch(r"F\d+|KP_\w+", detail):
                        raise TclError(f'bad event type or keysym "{part}"')
                else:
                    raise TclError(f'extra characters after detail in binding "{sequence}"')
            if kind is None:
                raise TclError(f'no event type or button # or keysym in "{sequence}"')
            found.append((kind, detail, modifiers, times))
    if not found:
        raise TclError("no events specified in binding")
    return tuple(found)


KEYSYMS = set(SYMBOLS.values()) | {"Escape", "Tab", "Delete", "Insert", "Home", "End", "Pause", "Print", "Shift_L", "Shift_R", "Control_L", "Control_R",
                                  "Alt_L", "Alt_R", "Super_L", "Super_R", "Meta_L", "Meta_R", "Scroll_Lock", "Clear", "Begin", "Cancel", "ISO_Left_Tab",
                                  "aacute", "eacute", "iacute", "oacute", "uacute", "atilde", "otilde", "acircumflex", "ecircumflex", "ocircumflex", "agrave"}


def best_binding(bindings, kind, detail, state, times, history):
    """The most specific binding for an event: Tk calls only this one."""
    best, score = None, None
    for sequence, action in bindings.items():
        *before, (wanted, wanted_detail, modifiers, wanted_times) = sequence
        if wanted != kind or (wanted_detail is not None and wanted_detail != detail) or modifiers & ~state or wanted_times > times:
            continue
        if before and [(one[0], one[1]) for one in before] != [(one[0], one[1]) for one in history[-1 - len(before):-1]]:
            continue
        value = (len(sequence), wanted_detail is not None, wanted_times, modifiers.bit_count())
        if score is None or value > score:
            best, score = action, value
    return best


# ---------------------------------------------------------------------- The application: events, timers and drawing

class App:
    """What all the windows share. Each program has only one page."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.windows = []           # Tk and Toplevel, from the back to the front
        self.timers, self.idle, self.next_id = {}, [], 1
        self.bindings_all, self.bindings_class = {}, {}
        self.focus, self.pointed, self.grabbed, self.modal, self.dragging = None, None, None, None, None
        self.clicks = (0, None, 0, 0, 0)        # time, button, x, y, times
        self.position, self.buttons, self.history = (0, 0), 0, []
        self.dirty, self.layout, self.refreshed = True, True, 0
        self.sent, self.ids, self.order, self.size, self.title, self.cursor = {}, {}, None, None, None, None
        self.waiting = []           # events
        self.clipboard, self.loops, self.stopped = "", 0, False
        self.default_root = None
        self.new_keys, self.keys = True, []         # for the buttons of phones

    # Timers

    def add_timer(self, delay, action):
        name = f"after#{self.next_id}"
        self.next_id += 1
        if delay is None:
            self.idle.append((name, action))
        else:
            self.timers[name] = (time.monotonic() + max(0, delay) / 1000, self.next_id, action)
        return name

    def cancel(self, name):
        self.timers.pop(name, None)
        self.idle = [one for one in self.idle if one[0] != name]

    def run_timers(self):
        now = time.monotonic()
        for name, (due, _, action) in sorted(self.timers.items(), key=lambda one: one[1][:2]):
            if due <= now and self.timers.pop(name, None):
                self.call(action)

    def run_idle(self):
        waiting, self.idle = self.idle, []
        for _, action in waiting:
            self.call(action)

    def call(self, action, *values):
        """Errors in the functions of the program are shown, and the window continues, as in Tk."""
        try:
            return action(*values)
        except SystemExit:
            raise
        except Exception:
            root = self.default_root or (self.windows[0]._root() if self.windows else None)
            if root is not None:
                root.report_callback_exception(*sys.exc_info())
            else:
                raise

    # Events from the page

    def update(self, over=lambda: False):
        """Attends to what is waiting, or until over() is true: the rest of the events is for the next window."""
        self.waiting += json.loads(_page.events())
        while self.waiting and not over():
            self.arrange()
            self.receive(self.waiting.pop(0))
        if over():
            return self.refresh()
        self.run_timers()
        self.run_idle()
        self.refresh()

    def wait(self, limit=None):
        """Sleeps until an event, a timer or the limit."""
        moments = [due for due, *_ in self.timers.values()] + ([limit] if limit is not None else [])
        pause = min(moments) - time.monotonic() if moments else 10
        if self.idle:
            pause = 0
        _page.sleep(max(0, min(pause, 10)) * 1000, True)

    def loop(self, over):
        """Attends to the windows until over() is true."""
        self.loops += 1
        try:
            while not over():
                self.update(over)
                if over():
                    break
                self.wait()
        finally:
            self.loops -= 1

    def receive(self, event):
        kind = event["type"]
        if not self.windows:
            return
        if kind in ("mousedown", "mouseup", "mousemove", "wheel"):
            self.pointer(kind, event)
        elif kind in ("keydown", "keyup"):
            self.key(kind, event)
        elif kind == "close":
            window = self.modal or self.windows[-1]
            window._close()

    def state(self, event):
        return (bool(event.get("shiftKey")) * 1 | bool(event.get("ctrlKey")) * 4 | bool(event.get("altKey")) * 8 | self.buttons)

    def window_at(self, x, y):
        for window in reversed(self.windows):
            if window._shown and window._covers(x, y):
                return window
        return None

    def pointer(self, kind, event):
        x, y = event["clientX"], event["clientY"]
        self.position = x, y
        if self.dragging:
            window, dx, dy = self.dragging
            window._x, window._y = x - dx, max(TITLE_HEIGHT, y - dy)
            window._moved = self.dirty = True
            if kind == "mouseup":
                self.dragging = None
            return
        window = self.window_at(x, y)
        if self.modal is not None and window is not self.modal and not (window is not None and window._above_modal):
            window = None
        if kind == "mousedown" and window is not None:
            menu = window if window._is_menu else None
            for one in [one for one in self.windows if one._is_menu and one is not menu and not one._leads_to(menu)]:
                one._dismiss()
            if window not in self.windows:
                return
            if not window._is_menu and window is not self.windows[0]:
                window.lift()
            if window._floating and y < window._y:      # its title
                if x > window._x + window._width - TITLE_HEIGHT:
                    window._close()
                else:
                    self.dragging = window, x - window._x, y - window._y
                return
        target = window._find(x, y) if window is not None and not (window._floating and y < window._y) else None
        if self.grabbed is not None and self.grabbed._alive:
            inside, target = target, self.grabbed
            if inside is not self.grabbed:
                inside = None
        else:
            self.grabbed, inside = None, target
        self.point_to(inside if self.grabbed else target, event)
        if target is None:
            return
        state = self.state(event)
        if kind == "mousemove":
            self.dispatch(target, "Motion", None, state, x=x, y=y)
        elif kind == "wheel":
            delta = -event["deltaY"]
            self.dispatch(target, "MouseWheel", None, state, x=x, y=y, delta=int(120 * (1 if delta > 0 else -1)) if delta else 0)
        else:
            button = {0: 1, 1: 2, 2: 3}.get(event["button"], 1)
            if kind == "mousedown":
                self.count_click(button, x, y)
                self.grabbed = target
                self.dispatch(target, "ButtonPress", button, state, times=self.clicks[4], x=x, y=y, num=button)
                self.buttons |= 0x80 << button
            else:
                self.dispatch(target, "ButtonRelease", button, state, times=self.clicks[4], x=x, y=y, num=button)
                self.buttons &= ~(0x80 << button)
                if not self.buttons:
                    self.grabbed = None
                    window = self.window_at(x, y)
                    self.point_to(window._find(x, y) if window is not None else None, event)

    def count_click(self, button, x, y):
        """Two clicks at the same place in half a second are a double click."""
        moment, last, last_x, last_y, times = self.clicks
        near = last == button and time.monotonic() - moment < 0.5 and abs(x - last_x) < 6 and abs(y - last_y) < 6
        self.clicks = time.monotonic(), button, x, y, times + 1 if near else 1

    def point_to(self, target, event):
        if target is self.pointed:
            return
        old, self.pointed = self.pointed, target
        state, (x, y) = self.state(event), self.position
        if old is not None and old._alive:
            self.dispatch(old, "Leave", None, state, x=x, y=y)
        if target is not None:
            self.dispatch(target, "Enter", None, state, x=x, y=y)

    def key(self, kind, event):
        name = event["key"]
        side = "_R" if event.get("location") == 2 else "_L"
        keysym = {"Shift": "Shift" + side, "Control": "Control" + side, "Alt": "Alt" + side, "Meta": "Super" + side}.get(name) or SYMBOLS.get(name, name)
        char = name if len(name) == 1 else CHARS.get(keysym, "")
        if event.get("ctrlKey") and len(name) == 1 and name.isascii() and name.isalpha():
            char = chr(ord(name.lower()) - 96)
        target = self.focus if self.focus is not None and self.focus._alive else self.windows[-1]
        window = target.winfo_toplevel()
        if self.modal is not None and window is not self.modal:
            target = self.modal
        state = self.state(event)
        self.dispatch(target, "KeyPress" if kind == "keydown" else "KeyRelease", keysym, state, x=self.position[0], y=self.position[1],
                      char=char, keysym=keysym, keycode=event.get("keyCode") or 0, keysym_num=ord(name) if len(name) == 1 else 0)

    def dispatch(self, widget, kind, detail, state=0, times=1, x=None, y=None, **values):
        """Calls the functions bound to an event: of the widget, of its class, of the window and of all."""
        if not widget._alive:
            return
        event = Event()
        event.type = EventType[kind] if kind != "Virtual" else EventType.VirtualEvent
        event.widget, event.state, event.time = widget, state, int(time.monotonic() * 1000) & 0x7fffffff
        if x is not None:
            left, top = widget._place()
            event.x_root, event.y_root = int(x), int(y)
            event.x, event.y = int(x - left), int(y - top)
        event.__dict__.update(values)
        if kind in ("KeyPress", "ButtonPress"):
            self.history = [*self.history[-6:], (kind, detail)]
        if kind != "Virtual" and widget._disabled() and kind in ("KeyPress", "ButtonPress"):
            state_blocks = True
        else:
            state_blocks = False
        if hasattr(widget, "_before_event"):
            event.times = times
            widget._before_event(kind, detail, event)
        for tag in widget.bindtags():
            if tag == str(widget):
                bindings = widget._bindings
            elif tag == "all":
                bindings = self.bindings_all
            elif tag == widget._class_name:
                action = None if state_blocks else getattr(widget, f"_on_{kind}", None)
                own = best_binding(self.bindings_class.get(tag, {}), kind, detail, state, times, self.history)
                if own and self.run_all(own, event):
                    return "break"
                if action and widget._alive:
                    event.times = times
                    if action(event) == "break":
                        return "break"
                continue
            else:
                window = widget.winfo_toplevel()
                bindings = window._bindings if tag == str(window) else self.bindings_class.get(tag, {})
            actions = best_binding(bindings, kind, detail, state, times, self.history)
            if actions and self.run_all(actions, event):
                return "break"
            if not widget._alive:
                return

    def run_all(self, actions, event):
        self.dirty = True
        for _, action in list(actions):
            if self.call(action, event) == "break":
                return True
        return False

    def set_focus(self, widget):
        old = self.focus
        if widget is old:
            return
        self.focus = widget
        self.dirty = True
        if old is not None and old._alive:
            self.dispatch(old, "FocusOut", None)
        if widget is not None:
            self.dispatch(widget, "FocusIn", None)
        _page.post(json.dumps({"type": "keyboard", "on": bool(widget is not None and widget._takes_text)}))

    # Drawing

    def arrange(self):
        """Gives each widget its size and place."""
        for _ in range(8):      # functions bound to <Configure> may change the layout again
            if not self.layout:
                break
            self.layout, self.dirty = False, True
            for window in list(self.windows):
                window._arrange_window()

    def items(self):
        found = []
        for window in self.windows:
            if window._shown:
                window._draw_window(found)
        return found

    def refresh(self, force=False):
        if not self.windows:
            if self.size is not None:       # the last one was closed
                self.size = self.order = self.title = self.cursor = None
                self.sent, self.ids = {}, {}
                self.new_keys, self.keys = True, []
                _page.post(json.dumps({"type": "close"}))
            return
        self.arrange()
        now = time.monotonic()
        if not self.dirty or (now - self.refreshed < 0.01 and not force and self.loops == 0):
            return
        self.dirty, self.refreshed = False, now
        if self.new_keys:
            self.new_keys = False
            keys = self.used_keys()
            if keys != self.keys:
                self.keys = keys
                _page.post(json.dumps({"type": "keys", "keys": keys, "window": True}))
        shown = [window for window in self.windows if window._shown]
        if not shown:
            return
        first = shown[0]
        width = max(window._x + window._width if window._floating else window._width for window in shown)
        height = max(window._y + window._height if window._floating else window._height for window in shown)
        size = max(first._width, min(width, 4000)), max(first._height, min(height, 4000))
        changed, order, kept, sent, ids = {}, [], {}, self.sent, self.ids
        for key, item in self.items():
            number = ids.get(key)
            if number is None:
                number = ids[key] = self.next_id
                self.next_id += 1
            order.append(number)
            if sent.get(number) != item:
                changed[number] = item
            kept[number] = item
        if len(kept) < len(ids) / 2:
            alive = set(kept)
            self.ids = {key: number for key, number in ids.items() if number in alive}
        self.sent = kept
        message = {"type": "window", "width": size[0], "height": size[1], "items": changed, "background": BACKGROUND}
        if order != self.order:
            self.order = message["order"] = order
        if changed or "order" in message or size != self.size:
            self.size = size
            _page.post(json.dumps(message))
        title = (self.modal or first)._title
        if title != self.title:
            self.title = title
            _page.post(json.dumps({"type": "title", "title": title}))
        pointed = self.pointed if self.pointed is not None and self.pointed._alive else first
        cursor = CURSORS.get(str(pointed._options.get("cursor") or ""), "default")
        if cursor != self.cursor:
            self.cursor = cursor
            _page.post(json.dumps({"type": "cursor", "cursor": cursor}))

    def used_keys(self):
        """The keys that the program reacts to: the ones of its bindings, or, when a function receives all, the ones found in its code."""
        found, any_key = set(), False
        queue, every = list(self.windows), [self.bindings_all, *self.bindings_class.values()]
        while queue:
            widget = queue.pop()
            every.append(widget._bindings if widget._uses_keys() else {})
            queue += widget._children_list()
        for bindings in every:
            for sequence in bindings:
                kind, detail, modifiers, _ = sequence[-1]
                if kind in ("KeyPress", "KeyRelease") and not modifiers & ~1:
                    any_key |= detail is None
                    found.add(key_name(detail) if detail else None)
        if any_key:
            found.update(getattr(sys.modules.get("pictures"), "compared_keys", ()))
        return sorted(found - {None})

    def nothing_can_happen(self):
        """Whether the windows only show something: no functions, timers or widgets to use. Then the main loop ends, and the picture stays."""
        if self.timers or self.idle or self.bindings_all or self.bindings_class:
            return False
        queue = list(self.windows)
        while queue:
            widget = queue.pop()
            if widget._interactive():
                return False
            queue += widget._children_list()
        return True


CURSORS = {"hand1": "pointer", "hand2": "pointer", "crosshair": "crosshair", "cross": "crosshair", "tcross": "crosshair", "plus": "crosshair", "xterm": "text",
           "ibeam": "text", "watch": "wait", "wait": "wait", "fleur": "move", "sb_h_double_arrow": "ew-resize", "sb_v_double_arrow": "ns-resize", "none": "none",
           "question_arrow": "help", "pencil": "crosshair", "X_cursor": "not-allowed", "circle": "not-allowed", "dotbox": "crosshair", "target": "crosshair"}
app = App()


# ---------------------------------------------------------------------- Variables

class Variable:
    _default = ""
    _count = 0
    _all = {}

    def __init__(self, master=None, value=None, name=None):
        if name is not None and not isinstance(name, str):
            raise TypeError("name must be a string")
        if app.default_root is None and master is None:
            raise RuntimeError("Too early to create variable: no default root window")
        self._name = name or f"PY_VAR{Variable._count}"
        Variable._count += 1
        self._watchers, self._traces = [], []
        old = Variable._all.get(self._name)
        Variable._all[self._name] = self
        if value is None and old is not None:
            self._value = old._value
        else:
            self._value = self._convert(self._default if value is None else value)

    def _convert(self, value):
        return value

    def __str__(self):
        return self._name

    def __eq__(self, other):
        return isinstance(other, Variable) and self._name == other._name and type(self) is type(other)

    __hash__ = object.__hash__

    def set(self, value):
        self._value = value
        app.dirty = True
        for action in list(self._watchers):
            action()
        for mode, name, action in list(self._traces):
            if mode in ("write", "w"):
                app.call(action, self._name, "", mode)

    initialize = set

    def get(self):
        for mode, name, action in list(self._traces):
            if mode in ("read", "r"):
                app.call(action, self._name, "", mode)
        return self._value

    def trace_add(self, mode, callback):
        name = f"{id(callback)}{getattr(callback, '__name__', '')}{len(self._traces)}"
        for one in (mode if isinstance(mode, (list, tuple)) else [mode]):
            self._traces.append((one, name, callback))
        return name

    def trace_variable(self, mode, callback):
        return self.trace_add({"w": "write", "r": "read", "u": "unset"}.get(mode, mode), callback)

    trace = trace_variable

    def trace_remove(self, mode, name):
        self._traces = [one for one in self._traces if one[1] != name]

    def trace_info(self):
        return [((mode,), name) for mode, name, _ in self._traces]


class StringVar(Variable):
    def get(self):
        value = super().get()
        return value if isinstance(value, str) else str(value)


class IntVar(Variable):
    _default = 0

    def get(self):
        value = super().get()
        try:
            return int(value)
        except (TypeError, ValueError):
            try:
                return int(float(value))
            except (TypeError, ValueError):
                raise TclError(f'expected floating-point number but got "{value}"') from None


class DoubleVar(Variable):
    _default = 0.0

    def get(self):
        value = super().get()
        try:
            return float(value)
        except (TypeError, ValueError):
            raise TclError(f'expected floating-point number but got "{value}"') from None


class BooleanVar(Variable):
    _default = False

    def _convert(self, value):
        return boolean(value)

    def set(self, value):
        super().set(boolean(value))

    initialize = set

    def get(self):
        return boolean(super().get())


# ---------------------------------------------------------------------- What all widgets have

ALIASES = {"bg": "background", "fg": "foreground", "bd": "borderwidth", "invcmd": "invalidcommand", "vcmd": "validatecommand"}
COLOR_OPTIONS = {"background", "foreground", "activebackground", "activeforeground", "disabledforeground", "disabledbackground", "highlightbackground",
                 "highlightcolor", "insertbackground", "readonlybackground", "selectbackground", "selectforeground", "selectcolor", "troughcolor",
                 "fill", "outline", "activefill", "activeoutline"}


def flatten(options):
    found = []
    for item in options:
        if isinstance(item, (tuple, list)):
            found += flatten(item)
        elif item is not None:
            found.append(item)
    return tuple(found)


class _Tk:
    """What programs call directly in `widget.tk`."""

    def call(self, *words):
        words = flatten(words)
        if words[:2] == ("after", "info"):
            return tuple(app.timers)
        if words[:3] == ("tk", "scaling", "-displayof") or words[:2] == ("tk", "scaling"):
            return 96 / 72
        if words[:2] in (("tk", "windowingsystem"), ("info", "patchlevel")):
            return "x11" if words[0] == "tk" else "8.6.16"
        if words[0] in ("wm", "update", "tk_focusFollowsMouse", "source", "set", "ttk::style", "package"):
            return ""
        raise missing(f"o comando {' '.join(map(str, words[:3]))} do Tcl")

    def mainloop(self, n=0):
        if app.windows:
            app.windows[0]._root().mainloop()

    def eval(self, script):
        return self.call(*script.split())

    def splitlist(self, value):
        return tuple(value) if isinstance(value, (tuple, list)) else tuple(str(value).split())

    def getboolean(self, value):
        return boolean(value)

    getint, getdouble = int, float

    def createcommand(self, *_):
        pass

    deletecommand = createcommand


tk_commands = _Tk()


class Misc:
    _last_id, _takes_text, _is_menu, _above_modal = 0, False, False, False
    _noarg_ = object()
    _windowingsystem = "x11"

    # Options

    @staticmethod
    def _full(name):
        name = name.rstrip("_")
        return ALIASES.get(name, name)

    def _check(self, name, value):
        if name in COLOR_OPTIONS:
            color(value)
        elif name == "font" and value:
            face(value)
        elif name == "state" and value not in ("normal", "disabled", "active", "readonly", "hidden", ""):
            raise TclError(f'bad state "{value}": must be active, disabled, or normal')
        elif name == "relief" and value not in ("raised", "sunken", "flat", "ridge", "groove", "solid", ""):
            raise TclError(f'bad relief "{value}": must be flat, groove, raised, ridge, solid, or sunken')
        return value

    def configure(self, cnf=None, **options):
        if isinstance(cnf, str):
            name = self._full(cnf)
            if name not in self._options:
                raise TclError(f'unknown option "-{cnf}"')
            return name, name, name.capitalize(), "", self._options[name]
        options = {**(cnf or {}), **options}
        if not options:
            return {name: (name, name, name.capitalize(), "", value) for name, value in self._options.items()}
        changed = {}
        for given, value in options.items():
            name = self._full(given)
            if value is None:
                continue
            if name not in self._options:
                raise TclError(f'unknown option "-{given}"')
            changed[name] = self._check(name, value)
        self._options.update(changed)
        self._watch(changed)
        self._changed(changed)
        app.layout = app.dirty = True

    config = configure

    def _watch(self, changed):
        """Redraws when a variable of the widget changes."""
        for name in ("textvariable", "variable", "listvariable"):
            if name in changed:
                variable = changed[name]
                if isinstance(variable, str) and variable:
                    variable = self._options[name] = Variable._all.get(variable) or StringVar(self, name=variable)
                old = self._watched.pop(name, None)
                if old:
                    old[0]._watchers.remove(old[1])
                if variable:
                    action = lambda name=name: self._variable_changed(name)
                    variable._watchers.append(action)
                    self._watched[name] = variable, action
                    self._variable_changed(name)

    def _variable_changed(self, name):
        app.layout = app.dirty = True

    def _changed(self, options):
        pass

    def cget(self, name):
        full = self._full(name)
        if full not in self._options:
            raise TclError(f'unknown option "-{name}"')
        value = self._options[full]
        return str(value) if isinstance(value, Variable) else value

    __getitem__ = cget

    def __setitem__(self, name, value):
        self.configure({name: value})

    def keys(self):
        return list(self._options)

    def __str__(self):
        return self._w

    def __repr__(self):
        return f"<{type(self).__module__}.{type(self).__qualname__} object {self._w}>"

    # The tree

    def _set_up(self, master, name=None):
        self.master, self.tk, self.children = master, tk_commands, {}
        self._bindings, self._watched, self._tags = {}, {}, None
        self._alive, self._width, self._height, self._x, self._y = True, 1, 1, 0, 0
        self._manager, self._place_options, self._columns, self._rows = None, {}, {}, {}
        self._propagate, self._mapped = True, False
        self._serial = Misc._last_id = Misc._last_id + 1
        self.widgetName = self._class_name.lower()
        if master is None:
            self._w, self._name = ".", name or "tk"
        else:
            if name is None:
                count = master.__dict__.setdefault("_counts", {})
                kind = type(self).__name__.lower()
                count[kind] = count.get(kind, 0) + 1
                name = f"!{kind}{count[kind] if count[kind] > 1 else ''}"
            elif str(name) in master.children:
                master.children[name].destroy()
            self._name = str(name)
            self._w = ("." if master._w == "." else master._w + ".") + self._name
            master.children[self._name] = self

    def _children_list(self):
        return [child for child in self.children.values()]

    def _inside(self):
        """Its children, except other windows, from the back to the front."""
        return sorted((child for child in self.children.values() if not isinstance(child, Window)), key=lambda child: child._serial)

    def _managed(self):
        """The widgets that this one arranges: its children, or others with in_=."""
        return [child for child in self._slaves if child._alive] if "_slaves" in self.__dict__ else []

    def _root(self):
        widget = self
        while widget.master is not None:
            widget = widget.master
        return widget

    def destroy(self):
        if not self._alive:
            return
        for child in list(self.children.values()):
            child.destroy()
        app.dispatch(self, "Destroy", None)
        self._forget_place()
        for variable, action in self._watched.values():
            variable._watchers.remove(action)
        self._alive = False
        app.new_keys = True
        if self.master is not None:
            self.master.children.pop(self._name, None)
        if app.focus is self:
            app.focus = None
        if app.pointed is self:
            app.pointed = None
        if app.modal is self:
            app.modal = None
        app.layout = app.dirty = True

    def nametowidget(self, name):
        widget, parts = self, str(name).split(".")
        if str(name).startswith("."):
            widget, parts = self._root(), parts[1:]
        for part in parts:
            if part:
                widget = widget.children[part]
        return widget

    _nametowidget = nametowidget

    def _register(self, action, subst=None, needcleanup=1):
        return action

    register = _register

    def _options_as(self, options):
        return options

    # Bindings

    def _bind_to(self, bindings, sequence, action, add):
        if sequence is None:
            return tuple(bindings)
        key = parse_sequence(sequence)
        if action is not None and key[-1][0] in ("KeyPress", "KeyRelease"):
            app.new_keys = app.dirty = True
        if action is None:
            return "\n".join(name for name, _ in bindings.get(key, ()))
        if action == "":
            bindings.pop(key, None)
            return ""
        name = f"{id(action)}{getattr(action, '__name__', '')}"
        bindings[key] = [*(bindings.get(key, ()) if add and add != "" else ()), (name, action)]
        return name

    def bind(self, sequence=None, func=None, add=None):
        return self._bind_to(self._bindings, sequence, func, add)

    def unbind(self, sequence, funcid=None):
        key = parse_sequence(sequence)
        app.new_keys = app.dirty = True
        rest = [one for one in self._bindings.get(key, ()) if funcid and one[0] != funcid]
        if rest:
            self._bindings[key] = rest
        else:
            self._bindings.pop(key, None)

    def bind_all(self, sequence=None, func=None, add=None):
        return self._bind_to(app.bindings_all, sequence, func, add)

    def unbind_all(self, sequence):
        app.bindings_all.pop(parse_sequence(sequence), None)

    def bind_class(self, name, sequence=None, func=None, add=None):
        return self._bind_to(app.bindings_class.setdefault(name, {}), sequence, func, add)

    def unbind_class(self, name, sequence):
        app.bindings_class.get(name, {}).pop(parse_sequence(sequence), None)

    def bindtags(self, tags=None):
        if tags is not None:
            self._tags = tuple(map(str, tags))
            return None
        window = self.winfo_toplevel()
        return self._tags or ((str(self), self._class_name, "all") if window is self else (str(self), self._class_name, str(window), "all"))

    def event_generate(self, sequence, **values):
        kind, detail, state, times = parse_sequence(sequence)[-1]
        x, y = self._place()
        if kind in ("KeyPress", "KeyRelease"):
            keysym = values.pop("keysym", detail)
            char = next((char for char, name in SYMBOLS.items() if name == keysym and len(char) == 1), keysym if keysym and len(keysym) == 1 else CHARS.get(keysym, ""))
            if values.get("state", state) & 1 and len(char) == 1 and char.isalpha():
                keysym = char = char.upper()
            values = {"keysym": keysym, "char": char, **values}
            detail = keysym
        elif kind in ("ButtonPress", "ButtonRelease"):
            values["num"] = detail = values.pop("button", detail)
            if kind == "ButtonPress" and times == 1:
                app.count_click(detail, x + values.get("x", 0), y + values.get("y", 0))
                times = app.clicks[4]
        values.pop("when", None)
        app.dispatch(self, kind, detail, values.pop("state", state) or 0, times, x=x + values.pop("x", 0), y=y + values.pop("y", 0), **values)

    def event_add(self, virtual, *sequences):
        for sequence in sequences:
            self.bind_all(sequence, lambda event: event.widget.event_generate(virtual), add="+")

    def event_delete(self, virtual, *sequences):
        pass

    def _uses_keys(self):
        return True

    def _interactive(self):
        return any(kind != "Configure" and kind != "Destroy" for sequence in self._bindings for kind, *_ in sequence)

    # Timers and the loop

    def after(self, ms, func=None, *args, **kw):
        if ms == "idle":
            return self.after_idle(func, *args)
        if func is None:
            limit = time.monotonic() + float(ms) / 1000
            app.refresh()
            _page.sleep(max(0, limit - time.monotonic()) * 1000)
            return None
        return app.add_timer(float(ms), lambda: func(*args, **kw))

    def after_idle(self, func, *args):
        return app.add_timer(None, lambda: func(*args))

    def after_cancel(self, name):
        if not name:
            raise ValueError("id must be a valid identifier returned from after or after_idle")
        app.cancel(name)

    def after_info(self, name=None):
        return tuple(app.timers)

    def update(self):
        if not self._alive:
            raise TclError('can\'t invoke "update" command: application has been destroyed')
        app.update()

    def update_idletasks(self):
        app.run_idle()
        app.refresh()

    def mainloop(self, n=0):
        app.stopped = False
        root = self._root()
        app.update()
        if app.nothing_can_happen():
            app.refresh(force=True)
            return
        app.loop(lambda: app.stopped or not root._alive)
        app.stopped = False

    def quit(self):
        app.stopped = True

    def wait_window(self, window=None):
        window = window or self
        app.loop(lambda: not window._alive)

    def wait_variable(self, name="PY_VAR"):
        variable = name if isinstance(name, Variable) else Variable._all[str(name)]
        changed = []
        watcher = lambda: changed.append(True)
        variable._watchers.append(watcher)
        try:
            app.loop(lambda: changed or not self._alive)
        finally:
            variable._watchers.remove(watcher)

    waitvar = wait_variable

    def wait_visibility(self, window=None):
        app.update()

    def report_callback_exception(self, kind, value, trace):
        self._root().report_callback_exception(kind, value, trace)

    def bell(self, displayof=0):
        pass

    # Focus and grab

    def focus_set(self):
        app.set_focus(self)

    focus = focus_force = focus_set

    def focus_get(self):
        return app.focus

    focus_displayof = focus_lastfor = focus_get

    def tk_focusNext(self):
        return self._next_focus(1)

    def tk_focusPrev(self):
        return self._next_focus(-1)

    def _next_focus(self, step):
        found = []

        def visit(widget):
            for child in widget._inside():
                if child._mapped:
                    if child._takes_focus() and not child._disabled():
                        found.append(child)
                    visit(child)
        visit(self.winfo_toplevel())
        if not found:
            return self
        return found[(found.index(self) + step) % len(found)] if self in found else found[0]

    def _takes_focus(self):
        return False

    def grab_set(self):
        app.modal = self.winfo_toplevel()

    grab_set_global = grab_set

    def grab_release(self):
        app.modal = None

    def grab_current(self):
        return app.modal

    def grab_status(self):
        return "local" if app.modal is self else None

    def _disabled(self):
        return str(self._options.get("state") or "") == "disabled"

    # The clipboard is the program's own

    def clipboard_clear(self, **_):
        app.clipboard = ""

    def clipboard_append(self, text, **_):
        app.clipboard += text

    def clipboard_get(self, **_):
        if not app.clipboard:
            raise TclError('CLIPBOARD selection doesn\'t exist or form "STRING" not defined')
        return app.clipboard

    selection_get = clipboard_get

    def selection_clear(self, **_):
        pass

    def option_add(self, pattern, value, priority=None):
        """Supports *Option and *Class.Option."""
        parts = [part for part in re.split(r"[*.]", pattern) if part]
        chosen_options.append((parts[-2] if len(parts) > 1 else None, self._full(parts[-1].lower()), value))

    def option_clear(self):
        chosen_options.clear()

    def option_readfile(self, *_):
        pass

    # Information

    def _place(self):
        """Its position in the page."""
        widget, x, y = self, 0, 0
        while widget is not None:
            x, y = x + widget._x, y + widget._y
            if isinstance(widget, Window):
                break
            widget = widget.master
        return x, y

    def winfo_toplevel(self):
        widget = self
        while not isinstance(widget, Window):
            widget = widget.master
        return widget

    def winfo_width(self):
        return int(self._width)

    def winfo_height(self):
        return int(self._height)

    def winfo_reqwidth(self):
        app.next_request += 1
        return int(self._request()[0])

    def winfo_reqheight(self):
        app.next_request += 1
        return int(self._request()[1])

    def winfo_x(self):
        return int(self._x)

    def winfo_y(self):
        return int(self._y)

    def winfo_rootx(self):
        return int(self._place()[0])

    def winfo_rooty(self):
        return int(self._place()[1])

    winfo_vrootx = winfo_vrooty = lambda self: 0

    def winfo_pointerx(self):
        return int(app.position[0])

    def winfo_pointery(self):
        return int(app.position[1])

    def winfo_pointerxy(self):
        return self.winfo_pointerx(), self.winfo_pointery()

    def winfo_screenwidth(self):
        return 1280

    def winfo_screenheight(self):
        return 720

    winfo_vrootwidth, winfo_vrootheight = winfo_screenwidth, winfo_screenheight

    def winfo_screenmmwidth(self):
        return 339

    def winfo_screenmmheight(self):
        return 190

    def winfo_screendepth(self):
        return 24

    winfo_depth = winfo_screendepth

    def winfo_fpixels(self, number):
        return float(pixels(number))

    def winfo_pixels(self, number):
        return whole(number)

    def winfo_rgb(self, name):
        value = color(name)
        return tuple(int(value[i:i + 2], 16) * 257 for i in (1, 3, 5)) if value else ()

    def winfo_children(self):
        return list(self.children.values())

    def winfo_exists(self):
        return self._alive

    def winfo_ismapped(self):
        app.arrange()
        return self._mapped

    winfo_viewable = winfo_ismapped

    def winfo_class(self):
        return self._class_name

    def winfo_name(self):
        return self._name

    def winfo_parent(self):
        return str(self.master or "")

    def winfo_manager(self):
        return self._manager or ("wm" if isinstance(self, Window) else "")

    def winfo_id(self):
        return self._serial

    def winfo_geometry(self):
        return f"{self.winfo_width()}x{self.winfo_height()}+{self.winfo_x()}+{self.winfo_y()}"

    def winfo_containing(self, x, y, displayof=0):
        window = app.window_at(x, y)
        return window._find(x, y) if window is not None else None

    def winfo_screen(self):
        return ":0.0"

    def winfo_visual(self):
        return "truecolor"

    def tk_setPalette(self, *args, **options):
        background = args[0] if args else options.get("background")
        if background:
            self.configure(background=background)

    def tk_bisque(self):
        pass

    def tk_strictMotif(self, boolean=None):
        return False

    def lift(self, above=None):
        self._serial = Misc._last_id = Misc._last_id + 1
        if isinstance(self, Window) and self in app.windows and app.windows[0] is not self:
            app.windows.remove(self)
            app.windows.append(self)
        app.dirty = True

    tkraise = lift

    def lower(self, below=None):
        self._serial = min((child._serial for child in self.master._inside()), default=0) - 1 if self.master is not None else 0
        app.dirty = True

    # Layout of the widgets inside this one

    def _slave_list(self):
        return self.__dict__.setdefault("_slaves", [])

    def pack_propagate(self, flag=_noarg_):
        if flag is Misc._noarg_:
            return self._propagate
        self._propagate = boolean(flag)
        app.layout = True

    propagate = grid_propagate = pack_propagate

    def pack_slaves(self):
        return [child for child in self._managed() if child._manager == "pack"]

    slaves = pack_slaves

    def place_slaves(self):
        return [child for child in self._managed() if child._manager == "place"]

    def grid_slaves(self, row=None, column=None):
        return [child for child in reversed(self._managed()) if child._manager == "grid"
                and (row is None or child._place_options["row"] <= row < child._place_options["row"] + child._place_options["rowspan"])
                and (column is None or child._place_options["column"] <= column < child._place_options["column"] + child._place_options["columnspan"])]

    def _grid_line(self, lines, index, cnf, options):
        options = {**(cnf or {}), **options}
        indexes = index if isinstance(index, (tuple, list, range)) else [index]
        if index == "all":
            size = self.grid_size()[0 if lines is self._columns else 1]
            indexes = range(size)
        for one in indexes:
            line = lines.setdefault(int(one), {"weight": 0, "minsize": 0, "pad": 0, "uniform": ""})
            if not options:
                return dict(line)
            for name, value in options.items():
                if name not in line:
                    raise TclError(f'bad option "-{name}": must be -minsize, -pad, -uniform, or -weight')
                line[name] = value if name == "uniform" else whole(value)
        app.layout = True

    def grid_columnconfigure(self, index, cnf=None, **options):
        return self._grid_line(self._columns, index, cnf, options)

    def grid_rowconfigure(self, index, cnf=None, **options):
        return self._grid_line(self._rows, index, cnf, options)

    columnconfigure, rowconfigure = grid_columnconfigure, grid_rowconfigure

    def grid_size(self):
        slaves = [child._place_options for child in self._managed() if child._manager == "grid"]
        return (max([one["column"] + one["columnspan"] for one in slaves] + [line + 1 for line in self._columns], default=0),
                max([one["row"] + one["rowspan"] for one in slaves] + [line + 1 for line in self._rows], default=0))

    size = grid_size

    def grid_anchor(self, anchor=None):
        pass

    def grid_bbox(self, column=None, row=None, col2=None, row2=None):
        app.arrange()
        slaves = self.grid_slaves(row, column)
        return (slaves[0]._x, slaves[0]._y, slaves[0]._width, slaves[0]._height) if slaves else (0, 0, 0, 0)

    def grid_location(self, x, y):
        app.arrange()
        for child in self.grid_slaves():
            if child._x <= x < child._x + child._width and child._y <= y < child._y + child._height:
                return child._place_options["column"], child._place_options["row"]
        return -1, -1

    def _edge(self):
        """The space that the border takes from the widgets inside: left, top, right, bottom."""
        edge = whole(self._options.get("borderwidth") or 0) + whole(self._options.get("highlightthickness") or 0)
        across, down = edge + self._pads("padx"), edge + self._pads("pady")
        return across, down, across, down

    def _pads(self, name):
        value = self._options.get(name) or 0
        return whole(value[0] if isinstance(value, (tuple, list)) else value)

    def _request(self):
        """The size that it wants, from what is inside or from its options."""
        if "_wanted" in self.__dict__ and self.__dict__.get("_wanted_at") == app.next_request:
            return self._wanted
        size = self._natural()
        slaves = [child for child in self._managed() if child._manager in ("pack", "grid")]
        if slaves and self._propagate:
            left, top, right, bottom = self._edge()
            width, height = pack_size(slaves) if slaves[0]._manager == "pack" else grid_size(self, slaves)
            size = width + left + right, height + top + bottom
        self._wanted, self._wanted_at = size, app.next_request
        return size

    def _natural(self):
        return max(1, whole(self._options.get("width") or 0)), max(1, whole(self._options.get("height") or 0))

    def _arrange(self):
        """Places what is inside, now that this widget has its size."""
        slaves = self._managed()
        left, top, right, bottom = self._edge()
        area = left, top, max(0, self._width - left - right), max(0, self._height - top - bottom)
        packed = [child for child in slaves if child._manager == "pack"]
        if packed:
            pack(packed, *area)
        gridded = [child for child in slaves if child._manager == "grid"]
        if gridded:
            grid(self, gridded, *area)
        for child in slaves:
            if child._manager == "place":
                child._place_itself(self)
        for child in slaves:
            child._arrange()

    def _resize(self, x, y, width, height):
        width, height = max(1, int(width)), max(1, int(height))
        changed = (width, height) != (self._width, self._height) or not self._mapped
        moved = (int(x), int(y)) != (self._x, self._y)
        self._x, self._y, self._width, self._height = int(x), int(y), width, height
        appeared, self._mapped = not self._mapped, True
        if changed:
            self._resized()
        if appeared:
            app.dispatch(self, "Map", None)
        if changed or moved:
            app.dispatch(self, "Configure", None, width=width, height=height, x=self._x if x is None else None, y=None)

    def _resized(self):
        pass

    # Drawing

    def _draw(self, items, x, y, clip):
        """Adds its items to the list, as (key, [kind, clip, ...])."""

    def _draw_all(self, items, x, y, clip):
        if not self._mapped or self._width < 1:
            return
        clip = crossing(clip, (x, y, self._width, self._height))
        if clip is None:
            return
        self._draw(items, x, y, clip)
        for child in self._inside():
            if child._mapped and child._manager:
                child._draw_all(items, x + child._x, y + child._y, clip)

    def _box(self, items, x, y, width, height, clip, background, relief="flat", border=0, name="box"):
        """A rectangle with a border of tkinter."""
        serial = self._serial
        items.append(((serial, name), ["rectangle", clip, x, y, width, height, background, None, 0, 0, None]))
        if not border or relief in ("flat", ""):
            return
        if relief == "solid":
            half = border / 2
            items.append(((serial, name, 1), ["rectangle", clip, x + half, y + half, width - border, height - border, None, "#000000", border, 0, None]))
            return
        light, dark = shade(background or BACKGROUND, 1.75), shade(background or BACKGROUND, 0.62)
        half = max(1, border // 2)
        rings = {"raised": [(0, border, light, dark)], "sunken": [(0, border, dark, light)],
                 "ridge": [(0, half, light, dark), (half, border - half, dark, light)], "groove": [(0, half, dark, light), (half, border - half, light, dark)]}[relief]
        for number, (start, wide, first, second) in enumerate(rings):
            a, b, c, d, w = x + start, y + start, x + width - start, y + height - start, wide
            items.append(((serial, name, number, 1), ["path", clip, [a, d, a, b, c, b, c - w, b + w, a + w, b + w, a + w, d - w], True, False, first, None, 0]))
            items.append(((serial, name, number, 2), ["path", clip, [a, d, c, d, c, b, c - w, b + w, c - w, d - w, a + w, d - w], True, False, second, None, 0]))

    def _find(self, x, y):
        """The widget below the pointer. x and y are in the page."""
        left, top = self._place()
        for child in reversed(self._inside()):
            if child._mapped and child._manager and left + child._x <= x < left + child._x + child._width and top + child._y <= y < top + child._y + child._height:
                return child._find(x, y)
        return self


app.next_request = 0
chosen_options = []         # from option_add


def crossing(first, second):
    x, y = max(first[0], second[0]), max(first[1], second[1])
    right, bottom = min(first[0] + first[2], second[0] + second[2]), min(first[1] + first[3], second[1] + second[3])
    return (x, y, right - x, bottom - y) if right > x and bottom > y else None


# ---------------------------------------------------------------------- pack, grid and place, with the rules of Tk

def pair(value):
    if isinstance(value, str) and " " in value.strip():
        value = value.split()
    if isinstance(value, (tuple, list)):
        return whole(value[0]), whole(value[-1])
    return whole(value), whole(value)


def pack_size(slaves):
    width = height = most_width = most_height = 0
    for child in slaves:
        options, (across, down) = child._place_options, child._outer()
        if options["side"] in ("top", "bottom"):
            most_width = max(most_width, across + width)
            height += down
        else:
            most_height = max(most_height, down + height)
            width += across
    return max(most_width, width), max(most_height, height)


def expansion(slaves, room, vertical):
    least, count = room, 0
    for child in slaves:
        size = child._outer()[1 if vertical else 0]
        along = child._place_options["side"] in (("top", "bottom") if vertical else ("left", "right"))
        if not along:
            if count:
                least = min(least, (room - size) // count)
        else:
            room -= size
            count += child._place_options["expand"]
    if count:
        least = min(least, room // count)
    return max(least, 0)


def stick(anchor, x, y, width, height, inner_width, inner_height):
    """Where something fits inside an area, following an anchor such as "nw"."""
    left = x if "w" in anchor and "c" not in anchor else x + width - inner_width if "e" in anchor and "c" not in anchor else x + (width - inner_width) / 2
    top = y if "n" in anchor and "c" not in anchor else y + height - inner_height if "s" in anchor and "c" not in anchor else y + (height - inner_height) / 2
    return left, top


def pack(slaves, x, y, width, height):
    for number, child in enumerate(slaves):
        options = child._place_options
        across, down = child._outer()
        if options["side"] in ("top", "bottom"):
            frame_width, frame_height = width, down
            if options["expand"]:
                frame_height += expansion(slaves[number:], height, True)
            frame_height = min(frame_height, height)
            height -= frame_height
            frame_x, frame_y = x, y
            if options["side"] == "top":
                y += frame_height
            else:
                frame_y = y + height
        else:
            frame_width, frame_height = across, height
            if options["expand"]:
                frame_width += expansion(slaves[number:], width, False)
            frame_width = min(frame_width, width)
            width -= frame_width
            frame_x, frame_y = x, y
            if options["side"] == "left":
                x += frame_width
            else:
                frame_x = x + width
        (left, right), (above, below) = options["padx"], options["pady"]
        room_x, room_y = frame_width - left - right, frame_height - above - below
        wanted_x, wanted_y = child._inner()
        size_x = room_x if options["fill"] in ("x", "both") else min(wanted_x, room_x)
        size_y = room_y if options["fill"] in ("y", "both") else min(wanted_y, room_y)
        if size_x <= 0 or size_y <= 0:
            child._mapped = False
            continue
        place_x, place_y = stick(options["anchor"], frame_x + left, frame_y + above, room_x, room_y, size_x, size_y)
        child._resize(place_x, place_y, size_x, size_y)


def line_sizes(lines, slaves, start, span, size_of, room=None):
    """The width of each column (or height of each row), with extra space given by weight."""
    count = max([child._place_options[start] + child._place_options[span] for child in slaves] + [line + 1 for line in lines], default=0)
    weights = [lines.get(i, {}).get("weight", 0) for i in range(count)]
    least = [lines.get(i, {}).get("minsize", 0) for i in range(count)]
    sizes, spans = list(least), []
    for child in slaves:
        first, many = child._place_options[start], child._place_options[span]
        wanted = size_of(child) + sum(lines.get(i, {}).get("pad", 0) for i in range(first, first + many))
        if many == 1:
            sizes[first] = max(sizes[first], wanted)
        else:
            spans.append((first, first + many, wanted))
    if spans:
        sizes = resolve(sizes, spans, weights)
    groups = {}
    for i in range(count):
        if name := lines.get(i, {}).get("uniform"):
            groups.setdefault(name, []).append(i)
    for group in groups.values():
        unit = max(sizes[i] / max(1, weights[i]) for i in group)
        for i in group:
            sizes[i] = round(unit * max(1, weights[i]))
    if room is not None and room != sum(sizes) and any(weights):
        extra = room - sum(sizes)
        if extra > 0:
            share(sizes, range(count), weights, extra)
        else:
            changing = [i for i in range(count) if weights[i]]
            while extra < 0 and changing:
                total, step = sum(weights[i] for i in changing), extra
                for i in list(changing):
                    cut = min(sizes[i] - least[i], max(1, round(-step * weights[i] / total)), -extra)
                    sizes[i] -= cut
                    extra += cut
                    if sizes[i] <= least[i]:
                        changing.remove(i)
    return sizes


def resolve(sizes, spans, weights):
    """Sizes for widgets that take several columns, as in Tk: each border between columns has a least and a greatest
    position, and the space left between them is given by weight."""
    count, least = len(sizes), [0]
    for end in range(1, count + 1):
        least.append(max([least[-1] + sizes[end - 1]] + [least[first] + wanted for first, last, wanted in spans if last == end]))
    most = [least[-1]] * (count + 1)
    for end in range(count, 0, -1):
        for first, last, wanted in spans:
            if last == end:
                most[first] = min(most[first], most[end] - wanted)
        most[end - 1] = min(most[end - 1], most[end] - sizes[end - 1])
    most[0] = 0
    at = 1
    while at <= count:
        if least[at] >= most[at]:
            at += 1
            continue
        end = next((i for i in range(at + 1, count + 1) if least[i] >= most[i]), count)
        inside = range(at - 1, end)
        total = sum(weights[i] for i in inside)
        shares = [weights[i] if total else 1 for i in inside]
        room, worst, place = most[end] - least[at - 1] - sum(sizes[i] for i in inside), 0, None
        position, seen, wanted = least[at - 1], 0, {}
        for i, part in zip(inside, shares):
            seen += part
            position += sizes[i]
            wanted[i + 1] = position + room * seen // sum(shares)
            over = max(wanted[i + 1] - most[i + 1], least[i + 1] - wanted[i + 1])
            if over > worst:
                worst, place = over, i + 1
        if place is None:
            for i, value in wanted.items():
                least[i] = most[i] = value
        else:       # this border goes to its limit, and the others are calculated again
            least[place] = most[place] = most[place] if wanted[place] > most[place] else least[place]
    return [b - a for a, b in zip(least, least[1:])]


def share(sizes, indexes, weights, extra):
    total = sum(weights[i] for i in indexes)
    given = seen = 0
    for i in indexes:
        weight = weights[i] if total else 1
        seen += weight
        until = extra * seen // (total or len(indexes))
        sizes[i] += until - given
        given = until


def grid_size(master, slaves):
    return (sum(line_sizes(master._columns, slaves, "column", "columnspan", lambda child: child._outer()[0])),
            sum(line_sizes(master._rows, slaves, "row", "rowspan", lambda child: child._outer()[1])))


def grid(master, slaves, x, y, width, height):
    columns = line_sizes(master._columns, slaves, "column", "columnspan", lambda child: child._outer()[0], width)
    rows = line_sizes(master._rows, slaves, "row", "rowspan", lambda child: child._outer()[1], height)
    for child in slaves:
        options = child._place_options
        left = x + sum(columns[:options["column"]])
        top = y + sum(rows[:options["row"]])
        (pad_left, pad_right), (above, below) = options["padx"], options["pady"]
        room_x = sum(columns[options["column"]:options["column"] + options["columnspan"]]) - pad_left - pad_right
        room_y = sum(rows[options["row"]:options["row"] + options["rowspan"]]) - above - below
        wanted_x, wanted_y = child._inner()
        sticky = options["sticky"]
        size_x = room_x if "e" in sticky and "w" in sticky else min(wanted_x, room_x)
        size_y = room_y if "n" in sticky and "s" in sticky else min(wanted_y, room_y)
        if size_x <= 0 or size_y <= 0:
            child._mapped = False
            continue
        place_x, place_y = stick(sticky, left + pad_left, top + above, room_x, room_y, size_x, size_y)
        child._resize(place_x, place_y, size_x, size_y)


class Managed:
    """The methods pack, grid and place of each widget."""

    PACK = {"side": "top", "fill": "none", "expand": 0, "anchor": "center", "padx": 0, "pady": 0, "ipadx": 0, "ipady": 0}
    GRID = {"row": None, "column": 0, "rowspan": 1, "columnspan": 1, "sticky": "", "padx": 0, "pady": 0, "ipadx": 0, "ipady": 0}
    PLACE = {"x": 0, "y": 0, "relx": 0, "rely": 0, "width": "", "height": "", "relwidth": "", "relheight": "", "anchor": "nw", "bordermode": "inside"}

    def _manage(self, manager, defaults, cnf, options):
        options = {**(cnf or {}), **options}
        options = {name.rstrip("_") if name in ("in_",) else name: value for name, value in options.items()}
        master = options.pop("in", None) or (self._place_options.get("in") if self._manager == manager else None) or self.master
        before, after = options.pop("before", None), options.pop("after", None)
        for name in options:
            if name not in defaults:
                raise TclError(f'bad option "-{name}": must be ' + ", ".join(f"-{one}" for one in sorted(defaults)))
        others = [child for child in master._managed() if child is not self and child._manager in ("pack", "grid") and child._manager != manager]
        if others and manager in ("pack", "grid"):
            raise TclError(f"cannot use geometry manager {manager} inside {master} which already has slaves managed by {others[0]._manager}")
        current = dict(self._place_options) if self._manager == manager else dict(defaults)
        current.update({name: value for name, value in options.items() if value is not None})
        current["in"] = master
        for name in ("padx", "pady"):
            if name in current:
                current[name] = pair(current[name])
        if manager == "pack":
            current["expand"] = int(boolean(current["expand"]))
            if current["side"] not in ("top", "bottom", "left", "right"):
                raise TclError(f'bad side "{current["side"]}": must be top, bottom, left, or right')
            if current["fill"] not in ("none", "x", "y", "both"):
                raise TclError(f'bad fill style "{current["fill"]}": must be none, x, y, or both')
        elif manager == "grid":
            if current["row"] is None:
                current["row"] = master.grid_size()[1]
            for name in ("row", "column", "rowspan", "columnspan"):
                current[name] = int(current[name])
            if current["row"] < 0 or current["column"] < 0:
                raise TclError(f'bad {"row" if current["row"] < 0 else "column"} value "{min(current["row"], current["column"])}": must be a non-negative integer')
            sticky = current["sticky"]
            current["sticky"] = "".join(sticky).lower() if isinstance(sticky, (tuple, list)) else str(sticky).lower().replace("+", "")
        slaves = master._slave_list()
        same = self._manager == manager and self in slaves and before is None and after is None
        if not same:
            self._leave_master()
            if before is not None or after is not None:
                slaves.insert(slaves.index(before) if before is not None else slaves.index(after) + 1, self)
            else:
                slaves.append(self)
        self._manager, self._place_options = manager, current
        app.layout = app.dirty = True

    def _leave_master(self):
        master = self._place_options.get("in")
        if master is not None and self in master.__dict__.get("_slaves", ()):
            master._slaves.remove(self)

    def _forget_place(self):
        self._leave_master()
        if self._mapped:
            self._mapped = False
            app.dispatch(self, "Unmap", None)
        self._manager = None
        app.layout = app.dirty = True

    def pack_configure(self, cnf=None, **options):
        self._manage("pack", self.PACK, cnf, options)

    def grid_configure(self, cnf=None, **options):
        if self._manager is None and not cnf and not options and "_kept" in self.__dict__:
            options = {name: value for name, value in self.__dict__.pop("_kept").items() if name != "in"}   # after grid_remove()
        self._manage("grid", self.GRID, cnf, options)

    def place_configure(self, cnf=None, **options):
        self._manage("place", self.PLACE, cnf, options)

    pack, grid, place = pack_configure, grid_configure, place_configure

    def pack_forget(self):
        self._forget_place()

    forget = place_forget = grid_forget = pack_forget

    def grid_remove(self):
        options = self._place_options
        self._forget_place()
        self._kept = options

    def _info(self, manager):
        return dict(self._place_options) if self._manager == manager else {}

    def pack_info(self):
        if self._manager != "pack":
            raise TclError(f'window "{self}" isn\'t packed')
        return self._info("pack")

    def grid_info(self):
        return self._info("grid")

    def place_info(self):
        return self._info("place")

    info = pack_info

    def _inner(self):
        width, height = self._request()
        return width + 2 * whole(self._place_options["ipadx"]), height + 2 * whole(self._place_options["ipady"])

    def _outer(self):
        width, height = self._inner()
        return width + sum(self._place_options["padx"]), height + sum(self._place_options["pady"])

    def _place_itself(self, master):
        options, (width, height) = self._place_options, self._request()
        left, top, right, bottom = master._edge() if options["bordermode"] == "inside" else (0, 0, 0, 0)
        room_x, room_y = master._width - left - right, master._height - top - bottom
        has = lambda name: options[name] not in ("", None)
        if has("width") or has("relwidth"):
            width = whole(options["width"] or 0) + float(options["relwidth"] or 0) * room_x
        if has("height") or has("relheight"):
            height = whole(options["height"] or 0) + float(options["relheight"] or 0) * room_y
        x, y = left + pixels(options["x"]) + float(options["relx"]) * room_x, top + pixels(options["y"]) + float(options["rely"]) * room_y
        anchor = str(options["anchor"])
        x -= width if "e" in anchor and "c" not in anchor else 0 if "w" in anchor else width / 2
        y -= height if "s" in anchor else 0 if "n" in anchor and "c" not in anchor else height / 2
        self._resize(round(x), round(y), round(width), round(height))


# ---------------------------------------------------------------------- Windows

class Wm:
    """Title, size and position of a window."""

    def wm_title(self, string=None):
        if string is None:
            return self._title
        self._title = str(string)
        app.dirty = True

    def wm_geometry(self, new=None):
        if new is None:
            app.arrange()
            return f"{self._width}x{self._height}+{int(self._x)}+{int(self._y)}"
        if new == "":
            self._fixed = None
        else:
            match = re.fullmatch(r"=?(?:(\d+)x(\d+))?(?:([+-])(-?\d+)([+-])(-?\d+))?", str(new).strip())
            if not match:
                raise TclError(f'bad geometry specifier "{new}"')
            if match[1]:
                self._fixed = int(match[1]), int(match[2])
            if match[3]:
                self._wanted_place = int(match[4]), int(match[6])
        app.layout = app.dirty = True

    def wm_protocol(self, name=None, func=None):
        if name is None:
            return tuple(self._protocols)
        if func is None:
            return self._protocols.get(name)
        self._protocols[name] = func

    def wm_resizable(self, width=None, height=None):
        if width is None:
            return True, True

    def _size_limit(self, name, width, height):
        if width is None:
            return self._limits.get(name, (1, 1))
        self._limits[name] = whole(width), whole(height)
        app.layout = True

    def wm_minsize(self, width=None, height=None):
        return self._size_limit("least", width, height)

    def wm_maxsize(self, width=None, height=None):
        return self._size_limit("most", width, height)

    def wm_attributes(self, *args, **options):
        if len(args) == 1 and not options:
            return {"-fullscreen": 0, "-topmost": 0, "-alpha": 1.0}.get(args[0], "")
        values = dict(zip((str(name).lstrip("-") for name in args[::2]), args[1::2])) | options
        if "fullscreen" in values:
            on = boolean(values["fullscreen"])
            _page.post(json.dumps({"type": "fullscreen", "on": on}))
            if on and self._fixed is None:
                self._fixed = 1280, 720
                app.layout = True

    def wm_state(self, new=None):
        if new is None:
            return "normal" if self._shown else "withdrawn"
        if new in ("withdrawn", "iconic"):
            self.wm_withdraw()
        else:
            if new == "zoomed" and self._fixed is None:
                self._fixed = 1280, 720
            self.wm_deiconify()

    def wm_withdraw(self):
        self._shown = False
        app.dirty = app.layout = True

    wm_iconify = wm_withdraw

    def wm_deiconify(self):
        self._shown = True
        app.dirty = app.layout = True

    def _nothing(self, *_, **__):
        return ""

    wm_iconbitmap = wm_iconphoto = wm_iconname = wm_overrideredirect = wm_transient = wm_aspect = wm_group = wm_focusmodel = wm_client = wm_command = \
        wm_positionfrom = wm_sizefrom = wm_frame = wm_iconmask = wm_iconposition = wm_iconwindow = wm_colormapwindows = _nothing
    title, geometry, protocol, resizable, minsize, maxsize = wm_title, wm_geometry, wm_protocol, wm_resizable, wm_minsize, wm_maxsize
    attributes, state, withdraw, iconify, deiconify = wm_attributes, wm_state, wm_withdraw, wm_iconify, wm_deiconify
    iconbitmap, iconphoto, iconname, overrideredirect, transient, aspect, group = (_nothing,) * 7


class Window(Misc, Wm):
    """What Tk and Toplevel have in common."""

    DEFAULTS = {"background": BACKGROUND, "borderwidth": 0, "class": "", "cursor": "", "height": 0, "highlightbackground": BACKGROUND, "highlightcolor": "#000000",
                "highlightthickness": 0, "menu": "", "padx": 0, "pady": 0, "relief": "flat", "takefocus": 0, "width": 0, "colormap": "", "visual": "",
                "container": 0, "use": "", "screen": ""}

    def _set_up_window(self, master, options, title, floating):
        self._set_up(master, options.pop("name", None))
        self._options = {**self.DEFAULTS}
        for kind, name, value in chosen_options:
            if name in self._options and kind in (None, self._class_name):
                self._options[name] = value
        self._title, self._floating, self._shown, self._fixed, self._wanted_place = title, floating, True, None, None
        self._protocols, self._limits, self._moved, self._bar = {}, {}, False, None
        self._mapped = True
        app.windows.append(self)
        self.configure(**options)
        app.layout = app.dirty = True

    def _changed(self, options):
        if "menu" in options:
            self._bar = options["menu"] or None
            if self._bar is not None:
                self._bar._window = self

    def _close(self):
        action = self._protocols.get("WM_DELETE_WINDOW")
        if action:
            app.call(action)
        else:
            self.destroy()

    def _interactive(self):
        own = [action for action in self._protocols.values() if getattr(action, "__module__", "") != "turtle"]
        return super()._interactive() or bool(own) or self._bar is not None

    def destroy(self):
        if self in app.windows:
            app.windows.remove(self)
        super().destroy()
        if not app.windows:
            app.refresh()

    def _forget_place(self):
        pass

    def _covers(self, x, y):
        top = self._y - (TITLE_HEIGHT if self._floating and not self._is_menu else 0)
        return self._x <= x < self._x + self._width and top <= y < self._y + self._height

    def _edge(self):
        left, top, right, bottom = super()._edge()
        return left, top + (self._bar._bar_height() if self._bar is not None else 0), right, bottom

    def _arrange_window(self):
        app.next_request += 1
        width, height = self._fixed or self._request()
        if self._fixed and self._bar is not None:
            height += self._bar._bar_height()
        if "least" in self._limits:
            width, height = max(width, self._limits["least"][0]), max(height, self._limits["least"][1])
        if "most" in self._limits:
            width, height = min(width, self._limits["most"][0]), min(height, self._limits["most"][1])
        if not self._fixed and not self._managed() and not self._options["width"]:
            width, height = max(width, 200), max(height, 200)       # an empty window, as in Tk
        x, y = 0, 0
        if self._floating:
            x, y = self._x, self._y
            if not self._moved:
                if self._wanted_place and app.windows[0] is not self:
                    x, y = self._wanted_place
                else:
                    first = app.windows[0]
                    x, y = (first._width - width) // 2, (first._height - height) // 2
                x, y = max(0, x), max(TITLE_HEIGHT if not self._is_menu else 0, y)
        self._mapped = True
        changed = (width, height) != (self._width, self._height)
        self._x, self._y, self._width, self._height = x, y, int(width), int(height)
        self._arrange()
        if changed:
            app.dispatch(self, "Configure", None, width=self._width, height=self._height)

    def _draw_window(self, items):
        x, y, width, height = self._x, self._y, self._width, self._height
        if self._floating and not self._is_menu:
            clip = x - 6, y - TITLE_HEIGHT - 6, width + 12, height + TITLE_HEIGHT + 12
            text = face("TkCaptionFont")
            items.append(((self._serial, "shadow"), ["rectangle", clip, x - 3, y - TITLE_HEIGHT - 2, width + 6, height + TITLE_HEIGHT + 5, "rgba(0,0,0,0.25)", None, 0, 8, None]))
            items.append(((self._serial, "title"), ["rectangle", clip, x, y - TITLE_HEIGHT, width, TITLE_HEIGHT, "#3b4a5a", None, 0, 0, None]))
            items.append(((self._serial, "name"), ["text", (x, y - TITLE_HEIGHT, max(1, width - TITLE_HEIGHT), TITLE_HEIGHT), x + 10, y - 9, self._title, text.css, "#ffffff", 0, False]))
            items.append(((self._serial, "close"), ["text", clip, x + width - 21, y - 9, "✕", text.css, "#ffffff", 0, False]))
        self._draw_all(items, x, y, (x, y, width, height))
        if self._bar is not None:
            self._bar._draw_bar(items, x, y, width)

    def _draw(self, items, x, y, clip):
        self._box(items, x, y, self._width, self._height, clip, color(self._options["background"]), self._options["relief"], whole(self._options["borderwidth"]))

    def _find(self, x, y):
        if self._bar is not None and self._y <= y < self._y + self._bar._bar_height():
            return self._bar
        return super()._find(x, y)


def report(kind, value, trace):
    """Shows an error of a function called by a window."""
    print("Exception in Tkinter callback", file=sys.stderr)
    here = __file__.rsplit("/", 1)[0]
    frames = [frame for frame in traceback.extract_tb(trace) if not frame.filename.startswith(here)]
    print("Traceback (most recent call last):\n" + "".join(traceback.format_list(frames) + traceback.format_exception_only(kind, value)), end="", file=sys.stderr)
