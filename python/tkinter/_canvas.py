"""Canvas: drawings whose items can be moved, changed and clicked."""

import math
import re

from . import _base
from ._base import TclError, app, color, face, flatten, pixels, whole
from ._images import image_named
from ._widgets import COMMON, FOCUS, HIGHLIGHT, Widget, wrap

LINE = {"fill": "#000000", "width": 1.0, "arrow": "none", "arrowshape": (8, 10, 3), "capstyle": "butt", "joinstyle": "round", "smooth": 0, "splinesteps": 12, "dash": "",
        "dashoffset": 0, "stipple": "", "offset": "", "activefill": "", "activewidth": 0.0, "activedash": "", "disabledfill": "", "disabledwidth": 0, "disableddash": ""}
SHAPE = {"fill": "", "outline": "#000000", "width": 1.0, "dash": "", "dashoffset": 0, "stipple": "", "outlinestipple": "", "offset": "", "outlineoffset": "", "activefill": "",
         "activeoutline": "", "activewidth": 0.0, "activedash": "", "activestipple": "", "activeoutlinestipple": "", "disabledfill": "", "disabledoutline": "",
         "disabledwidth": 0, "disableddash": "", "disabledstipple": "", "disabledoutlinestipple": ""}
OPTIONS = {
    "line": LINE, "rectangle": SHAPE, "oval": SHAPE, "arc": {**SHAPE, "start": 0.0, "extent": 90.0, "style": "pieslice"},
    "polygon": {**SHAPE, "fill": "#000000", "outline": "", "smooth": 0, "splinesteps": 12, "joinstyle": "round"},
    "text": {"text": "", "fill": "#000000", "font": "TkDefaultFont", "anchor": "center", "justify": "left", "width": 0, "angle": 0.0, "underline": -1, "activefill": "",
             "disabledfill": "", "stipple": "", "offset": ""},
    "image": {"image": "", "anchor": "center", "activeimage": "", "disabledimage": ""},
    "window": {"window": "", "anchor": "center", "width": 0, "height": 0},
}


class Item:
    __slots__ = ("number", "kind", "points", "options", "tags", "drawn", "place", "box")

    def __init__(self, number, kind, points, options):
        self.number, self.kind, self.points, self.options, self.tags, self.drawn, self.place, self.box = number, kind, points, options, (), None, None, None

    def changed(self):
        self.drawn = self.box = None


class Canvas(Widget):
    _class_name = "Canvas"
    DEFAULTS = {**COMMON, **FOCUS, "width": 378, "height": 265, "closeenough": 1.0, "confine": 1, "scrollregion": "", "xscrollcommand": "", "yscrollcommand": "",
                "xscrollincrement": 0, "yscrollincrement": 0, "insertbackground": "#000000", "insertborderwidth": 0, "insertofftime": 300, "insertontime": 600,
                "insertwidth": 2, "selectbackground": HIGHLIGHT, "selectborderwidth": 1, "selectforeground": "#ffffff", "state": "normal", "offset": "0,0"}

    def _create(self):
        self._items, self._next, self._item_bindings, self._left, self._top, self._current, self._held, self._scan = {}, 1, {}, 0, 0, None, None, None

    def _interactive(self):
        return super()._interactive() or any(kind not in ("Configure",) for bindings in self._item_bindings.values() for sequence in bindings for kind, *_ in sequence)

    # Items

    def _create_item(self, kind, args, options):
        args = flatten(args)
        if args and isinstance(args[-1], dict):
            options = {**args[-1], **options}
            args = args[:-1]
        if len(args) == 1 and isinstance(args[0], str) and " " in args[0]:
            args = args[0].split()
        points = [float(pixels(value)) for value in args]
        least = {"line": 4, "rectangle": 4, "oval": 4, "arc": 4, "polygon": 2}.get(kind, 2)
        if len(points) < least or len(points) % 2:
            wanted = "an even number" if kind in ("line", "polygon") and len(points) % 2 else f"at least {least}" if kind == "line" else "0 or 4" if least == 4 else least
            raise TclError(f"wrong # coordinates: expected {wanted}, got {len(points)}")
        item = Item(self._next, kind, self._ordered(kind, points), {**OPTIONS[kind], "state": "", "tags": ""})
        self._configure_item(item, options)
        self._items[self._next] = item
        self._next += 1
        app.dirty = True
        return item.number

    @staticmethod
    def _ordered(kind, points):
        if kind in ("rectangle", "oval", "arc"):
            x1, y1, x2, y2 = points[:4]
            return [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
        return points

    def _configure_item(self, item, options):
        for given, value in options.items():
            name = given.rstrip("_")
            name = {"bg": "background", "fg": "fill"}.get(name, name)
            if name not in item.options:
                raise TclError(f'unknown option "-{given}"')
            if value is None:
                continue
            if name in ("fill", "outline", "activefill", "activeoutline"):
                color(value)
            elif name == "font":
                face(value)
            elif name == "tags":
                value = tuple(value.split()) if isinstance(value, str) else tuple(map(str, value))
                item.tags = value
            elif name == "window" and value:
                widget = value if isinstance(value, Widget) else self.nametowidget(value)
                widget._leave_master()
                widget._manager, widget._place_options, value = "canvas", {"in": self}, widget
            item.options[name] = value
        item.changed()
        app.dirty = True
        if item.kind == "window":
            app.layout = True

    def create_line(self, *args, **options):
        return self._create_item("line", args, options)

    def create_rectangle(self, *args, **options):
        return self._create_item("rectangle", args, options)

    def create_oval(self, *args, **options):
        return self._create_item("oval", args, options)

    def create_arc(self, *args, **options):
        return self._create_item("arc", args, options)

    def create_polygon(self, *args, **options):
        return self._create_item("polygon", args, options)

    def create_text(self, *args, **options):
        return self._create_item("text", args, options)

    def create_image(self, *args, **options):
        return self._create_item("image", args, options)

    def create_window(self, *args, **options):
        return self._create_item("window", args, options)

    def create_bitmap(self, *args, **options):
        raise _base.missing("create_bitmap")

    def _chosen(self, wanted):
        """The items with a number or tag, from the back to the front."""
        if isinstance(wanted, int):
            item = self._items.get(wanted)
            return [item] if item else []
        wanted = str(wanted)
        if wanted.isdigit():
            return self._chosen(int(wanted))
        if wanted == "all":
            return list(self._items.values())
        if wanted == "current":
            return [self._items[self._current]] if self._current in self._items else []
        if re.search(r"[&|!^()]", wanted):
            expression = re.sub(r"[^\s&|!^()]+", lambda match: f"({match[0]!r} in tags)", wanted).replace("&&", " and ").replace("||", " or ").replace("^", "!=").replace("!(", " not (")
            return [item for item in self._items.values() if eval(expression, {}, {"tags": item.tags})]
        return [item for item in self._items.values() if wanted in item.tags]

    def itemconfigure(self, wanted, cnf=None, **options):
        items = self._chosen(wanted)
        if isinstance(cnf, str):
            return (cnf, "", "", "", items[0].options[cnf]) if items else None
        options = {**(cnf or {}), **options}
        if not options:
            return {name: (name, "", "", "", value) for name, value in items[0].options.items()} if items else {}
        for item in items:
            self._configure_item(item, options)

    itemconfig = itemconfigure

    def itemcget(self, wanted, option):
        items = self._chosen(wanted)
        if not items:
            return ""
        name = option.rstrip("_").lstrip("-")
        if name not in items[0].options:
            raise TclError(f'unknown option "-{option}"')
        value = items[0].options[name]
        return " ".join(value) if name == "tags" and value else "" if name == "tags" else str(value)

    def coords(self, wanted, *args):
        items, args = self._chosen(wanted), flatten(args)
        if not args:
            return list(items[0].points) if items else []
        if items:
            item, points = items[0], [float(pixels(value)) for value in args]
            if len(points) % 2:
                raise TclError(f"wrong # coordinates: expected an even number, got {len(points)}")
            if item.points != points:
                item.points = self._ordered(item.kind, points)
                item.changed()
                app.dirty = True
                app.layout |= item.kind == "window"
        return []

    def move(self, wanted, x, y):
        x, y = pixels(x), pixels(y)
        if x or y:
            for item in self._chosen(wanted):
                item.points = [value + (y if i % 2 else x) for i, value in enumerate(item.points)]
                item.changed()
                app.layout |= item.kind == "window"
            app.dirty = True

    def moveto(self, wanted, x="", y=""):
        items = self._chosen(wanted)
        if items:
            left, top, *_ = self._box_of(items[0])
            self.move(wanted, 0 if x == "" else x - left, 0 if y == "" else y - top)

    def scale(self, wanted, x, y, scale_x, scale_y):
        for item in self._chosen(wanted):
            item.points = self._ordered(item.kind, [(y + (value - y) * scale_y) if i % 2 else (x + (value - x) * scale_x) for i, value in enumerate(item.points)])
            item.changed()
        app.dirty = True

    def delete(self, *wanted):
        for one in wanted:
            for item in self._chosen(one):
                del self._items[item.number]
                if item.kind == "window" and item.options["window"]:
                    item.options["window"]._mapped = False
        app.dirty = True

    def type(self, wanted):
        items = self._chosen(wanted)
        return items[0].kind if items else None

    def tag_raise(self, wanted, above=None):
        self._restack(wanted, above, True)

    lift = tkraise = tag_raise

    def tag_lower(self, wanted, below=None):
        self._restack(wanted, below, False)

    lower = tag_lower

    def _restack(self, wanted, near, up):
        moved = self._chosen(wanted)
        numbers = {item.number for item in moved}
        if not moved:
            return
        if near is None and (list(self._items)[-len(moved):] if up else list(self._items)[:len(moved)]) == [item.number for item in moved]:
            return
        rest = [item for item in self._items.values() if item.number not in numbers]
        if near is None:
            place = len(rest) if up else 0
        else:
            targets = {item.number for item in self._chosen(near)}
            places = [i for i, item in enumerate(rest) if item.number in targets]
            if not places:
                return
            place = places[-1] + 1 if up else places[0]
        self._items = {item.number: item for item in [*rest[:place], *moved, *rest[place:]]}
        app.dirty = True

    # Tags and searches

    def addtag(self, new, how, *args):
        for number in self.find(how, *args):
            item = self._items[number]
            if new not in item.tags:
                item.tags = item.options["tags"] = (*item.tags, new)

    def addtag_withtag(self, new, wanted):
        self.addtag(new, "withtag", wanted)

    def addtag_all(self, new):
        self.addtag(new, "all")

    def addtag_above(self, new, wanted):
        self.addtag(new, "above", wanted)

    def addtag_below(self, new, wanted):
        self.addtag(new, "below", wanted)

    def addtag_closest(self, new, x, y, halo=None, start=None):
        self.addtag(new, "closest", x, y)

    def addtag_enclosed(self, new, *area):
        self.addtag(new, "enclosed", *area)

    def addtag_overlapping(self, new, *area):
        self.addtag(new, "overlapping", *area)

    def dtag(self, wanted, tag=None):
        for item in self._chosen(wanted):
            item.tags = item.options["tags"] = tuple(one for one in item.tags if one != str(tag or wanted))

    def gettags(self, wanted):
        items = self._chosen(wanted)
        return (*items[0].tags, *(("current",) if items[0].number == self._current else ())) if items else ()

    def find(self, how, *args):
        items = list(self._items.values())
        if how == "all":
            return tuple(self._items)
        if how == "withtag":
            return tuple(item.number for item in self._chosen(args[0]))
        if how in ("above", "below"):
            chosen, numbers = self._chosen(args[0]), list(self._items)
            if not chosen:
                return ()
            place = numbers.index(chosen[-1 if how == "above" else 0].number) + (1 if how == "above" else -1)
            return (numbers[place],) if 0 <= place < len(numbers) else ()
        if how == "closest":
            x, y = args[:2]
            shown = [item for item in items if self._visible(item)]
            return (min(reversed(shown), key=lambda item: self._distance(item, x, y)).number,) if shown else ()
        x1, y1, x2, y2 = (pixels(value) for value in args)
        x1, x2, y1, y2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
        found = []
        for item in items:
            if not self._visible(item):
                continue
            left, top, right, bottom = self._box_of(item)
            if how == "enclosed":
                hit = left >= x1 and top >= y1 and right <= x2 and bottom <= y2
            else:
                hit = left <= x2 and right >= x1 and top <= y2 and bottom >= y1 and self._touches(item, x1, y1, x2, y2)
            if hit:
                found.append(item.number)
        return tuple(found)

    def find_all(self):
        return self.find("all")

    def find_withtag(self, wanted):
        return self.find("withtag", wanted)

    def find_above(self, wanted):
        return self.find("above", wanted)

    def find_below(self, wanted):
        return self.find("below", wanted)

    def find_closest(self, x, y, halo=None, start=None):
        return self.find("closest", x, y)

    def find_enclosed(self, x1, y1, x2, y2):
        return self.find("enclosed", x1, y1, x2, y2)

    def find_overlapping(self, x1, y1, x2, y2):
        return self.find("overlapping", x1, y1, x2, y2)

    def bbox(self, *wanted):
        boxes = [self._box_of(item) for one in wanted for item in self._chosen(one) if self._visible(item)]
        if not boxes:
            return None
        return (math.floor(min(box[0] for box in boxes)), math.floor(min(box[1] for box in boxes)), math.ceil(max(box[2] for box in boxes)), math.ceil(max(box[3] for box in boxes)))

    # Shapes

    @staticmethod
    def _visible(item):
        return str(item.options["state"]) != "hidden"

    def _width_of(self, item):
        return float(pixels(item.options.get("width") or 0))

    def _text_lines(self, item):
        font, limit = face(item.options["font"]), whole(item.options["width"] or 0)
        lines = []
        for line in str(item.options["text"]).split("\n"):
            lines += wrap(line, font, limit) if limit else [line]
        return font, lines, max(map(font.width, lines)), len(lines) * font.line

    def _corner(self, item, width, height):
        """The upper left corner of a text, image or window, from its anchor."""
        x, y = item.points[:2]
        anchor = str(item.options["anchor"])
        centered = anchor == "center"
        left = 0 if not centered and "w" in anchor else width if not centered and "e" in anchor else width / 2
        top = 0 if not centered and "n" in anchor else height if not centered and "s" in anchor else height / 2
        return x - left, y - top

    def _size_of(self, item):
        if item.kind == "text":
            return self._text_lines(item)[2:]
        if item.kind == "image":
            image = image_named(item.options["image"])
            return (image.width(), image.height()) if image else (0, 0)
        widget = item.options["window"]
        if not widget:
            return 0, 0
        width, height = widget._request()
        return whole(item.options["width"] or 0) or width, whole(item.options["height"] or 0) or height

    def _box_of(self, item):
        """The rectangle around an item, as bbox() gives it."""
        if item.box is None or item.kind in ("image", "window"):
            if item.kind in ("text", "image", "window"):
                width, height = self._size_of(item)
                left, top = self._corner(item, width, height)
                box = left, top, left + width, top + height
                angle = float(item.options.get("angle") or 0)
                if angle:
                    corners = [self._turn(item, x, y, angle) for x in (left, left + width) for y in (top, top + height)]
                    box = min(x for x, _ in corners), min(y for _, y in corners), max(x for x, _ in corners), max(y for _, y in corners)
            else:
                xs, ys = item.points[::2], item.points[1::2]
                edge = self._width_of(item) / 2 if item.kind == "line" or item.options["outline"] else 0
                if item.kind == "line":
                    edge = max(1, int(2 * edge + 0.5)) + 1 + (item.options["arrowshape"][2] if str(item.options["arrow"]) != "none" and isinstance(item.options["arrowshape"], (tuple, list)) else 0)
                else:
                    edge += item.kind == "polygon"
                if item.kind == "arc":
                    points = self._arc_points(item)
                    xs, ys = points[::2], points[1::2]
                box = min(xs) - edge, min(ys) - edge, max(xs) + edge, max(ys) + edge
            item.box = box
        return item.box

    @staticmethod
    def _turn(item, x, y, angle):
        cos, sin, (cx, cy) = math.cos(math.radians(angle)), math.sin(math.radians(angle)), item.points[:2]
        return cx + (x - cx) * cos + (y - cy) * sin, cy - (x - cx) * sin + (y - cy) * cos

    def _arc_points(self, item):
        x1, y1, x2, y2 = item.points
        start, extent = float(item.options["start"]), float(item.options["extent"])
        steps = max(2, int(abs(extent) / 5))
        angles = [math.radians(start + extent * i / steps) for i in range(steps + 1)]
        points = [(x1 + (x2 - x1) / 2 * (1 + math.cos(angle)), y1 + (y2 - y1) / 2 * (1 - math.sin(angle))) for angle in angles]
        if item.options["style"] == "pieslice":
            points.append(((x1 + x2) / 2, (y1 + y2) / 2))
        return [value for point in points for value in point]

    def _outline_points(self, item):
        """The points of the edge, for searches by position, and whether they close."""
        if item.kind == "line":
            return (self._curve(item.points, False) if _base.boolean(item.options["smooth"] or 0) else item.points), False
        if item.kind == "polygon":
            return (self._curve(item.points, True) if _base.boolean(item.options["smooth"] or 0) else item.points), True
        if item.kind == "arc":
            return self._arc_points(item), item.options["style"] != "arc"
        if item.kind == "oval":
            x1, y1, x2, y2 = item.points
            return [value for i in range(36) for value in ((x1 + x2) / 2 + (x2 - x1) / 2 * math.cos(i * math.pi / 18), (y1 + y2) / 2 + (y2 - y1) / 2 * math.sin(i * math.pi / 18))], True
        x1, y1, x2, y2 = item.points if item.kind == "rectangle" else self._box_of(item)
        return [x1, y1, x2, y1, x2, y2, x1, y2], True

    @staticmethod
    def _curve(points, closed):
        pairs = list(zip(points[::2], points[1::2]))
        if len(pairs) < 3:
            return points
        if closed and pairs[0] != pairs[-1]:
            pairs = [*pairs, pairs[0], pairs[1]]
        found, last = [] if closed else list(pairs[0]), len(pairs) - 2
        for i in range(1, last + 1):
            a = pairs[0] if i == 1 and not closed else ((pairs[i - 1][0] + pairs[i][0]) / 2, (pairs[i - 1][1] + pairs[i][1]) / 2)
            c = pairs[-1] if i == last and not closed else ((pairs[i][0] + pairs[i + 1][0]) / 2, (pairs[i][1] + pairs[i + 1][1]) / 2)
            for step in range(1, 7):
                t = step / 6
                found += [(1 - t) ** 2 * a[axis] + 2 * t * (1 - t) * pairs[i][axis] + t * t * c[axis] for axis in (0, 1)]
        return found

    def _solid(self, item):
        return item.kind in ("text", "image", "window") or (item.kind != "line" and bool(item.options["fill"]))

    def _distance(self, item, x, y):
        if item.kind == "oval":
            x1, y1, x2, y2 = item.points
            a, b = max((x2 - x1) / 2, 0.1), max((y2 - y1) / 2, 0.1)
            far = math.hypot((x - (x1 + x2) / 2) / a, (y - (y1 + y2) / 2) / b)
            if far <= 1 and self._solid(item):
                return 0
            return max(0, abs(far - 1) * min(a, b) - (self._width_of(item) / 2 if item.options["outline"] else 0))
        points, closed = self._outline_points(item)
        if closed and self._solid(item) and inside(points, x, y):
            return 0
        pairs = list(zip(points[::2], points[1::2]))
        if closed:
            pairs.append(pairs[0])
        if len(pairs) == 1:
            pairs *= 2
        near = min(to_segment(x, y, *a, *b) for a, b in zip(pairs, pairs[1:]))
        return max(0, near - (self._width_of(item) / 2 if item.kind == "line" or item.options.get("outline") else 0))

    def _touches(self, item, x1, y1, x2, y2):
        """Whether an item, and not only its rectangle, crosses an area."""
        if item.kind in ("rectangle", "text", "image", "window") and self._solid(item):
            return True
        middle = (x1 + x2) / 2, (y1 + y2) / 2
        if self._distance(item, *middle) <= 0.5:
            return True
        points, closed = self._outline_points(item)
        pairs = list(zip(points[::2], points[1::2]))
        if any(x1 <= x <= x2 and y1 <= y <= y2 for x, y in pairs):
            return True
        pairs += pairs[:1] if closed else []
        sides = [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]
        return any(crosses(a, b, c, d) for a, b in zip(pairs, pairs[1:]) for c, d in sides)

    # View

    def canvasx(self, x, gridspacing=None):
        x = pixels(x) + self._left
        return float(round(x / gridspacing) * gridspacing if gridspacing else x)

    def canvasy(self, y, gridspacing=None):
        y = pixels(y) + self._top
        return float(round(y / gridspacing) * gridspacing if gridspacing else y)

    def _region(self):
        region = self._options["scrollregion"]
        if not region:
            return None
        return [pixels(value) for value in (region.split() if isinstance(region, str) else region)]

    def _view(self, name, args):
        across = name == "x"
        inset, region = self._border + self._ring, self._region()
        size, now = (self._width if across else self._height) - 2 * inset, (self._left if across else self._top) + inset
        start, end = ((region[0], region[2]) if across else (region[1], region[3])) if region else (0, size)
        total = max(1, end - start)
        if not args:
            return max(0.0, (now - start) / total), min(1.0, (now - start + size) / total)
        step = whole(self._options[f"{name}scrollincrement"] or 0)
        if args[0] == "moveto":
            now = start + int(float(args[1]) * total + 0.5)
        else:
            now += int(args[1]) * (size * 0.9 if str(args[2]).startswith("page") else step or size / 10)
        if region and _base.boolean(self._options["confine"]):
            now = confined(now, size, start, end)
        now = (round(now / step) * step if step else round(now)) - inset
        if across:
            self._left = now
        else:
            self._top = now
        app.dirty = True
        self._tell_scroll()

    def xview(self, *args):
        return self._view("x", args)

    def yview(self, *args):
        return self._view("y", args)

    def xview_moveto(self, fraction):
        self.xview("moveto", fraction)

    def yview_moveto(self, fraction):
        self.yview("moveto", fraction)

    def xview_scroll(self, number, what):
        self.xview("scroll", number, what)

    def yview_scroll(self, number, what):
        self.yview("scroll", number, what)

    def scan_mark(self, x, y):
        self._scan = x, y, self._left, self._top

    def scan_dragto(self, x, y, gain=10):
        from_x, from_y, left, top = self._scan
        self._left, self._top = round(left - gain * (x - from_x)), round(top - gain * (y - from_y))
        app.dirty = True
        self._tell_scroll()

    def _tell_scroll(self):
        for name in ("x", "y"):
            command = self._options[f"{name}scrollcommand"]
            if command:
                app.call(command, *map(str, self._view(name, ())))

    def _changed(self, options):
        if "scrollregion" in options and self._mapped:
            self._keep_inside()
            self._tell_scroll()

    def _keep_inside(self):
        region = self._region()
        if region and _base.boolean(self._options["confine"]):
            inset = self._border + self._ring
            self._left = round(confined(self._left + inset, self._width - 2 * inset, region[0], region[2])) - inset
            self._top = round(confined(self._top + inset, self._height - 2 * inset, region[1], region[3])) - inset

    def _resized(self):
        self._keep_inside()
        self._tell_scroll()

    def _natural(self):
        edge = 2 * (self._border + self._ring)
        return whole(self._options["width"]) + edge, whole(self._options["height"]) + edge

    def _arrange(self):
        for item in self._items.values():
            if item.kind == "window" and item.options["window"]:
                widget, (width, height) = item.options["window"], self._size_of(item)
                left, top = self._corner(item, width, height)
                widget._manager = "canvas"
                widget._resize(left - self._left, top - self._top, width, height)
                widget._arrange()
        super()._arrange()

    # Drawing

    def _draw(self, items, x, y, clip):
        clip = self._draw_frame(items, x, y, clip)
        if clip is None:
            return
        place, serial, current = (x - self._left, y - self._top, clip), self._serial, self._current
        for item in self._items.values():
            if item.drawn is None or item.place != place or item.kind == "image":
                item.drawn, item.place = self._items_for(item, *place, item.number == current), place
            for number, drawn in enumerate(item.drawn):
                items.append(((serial, "item", item.number, number), drawn))

    def _items_for(self, item, dx, dy, clip, active):
        options, kind = item.options, item.kind
        state = str(options["state"] or self._options["state"])
        if state == "hidden" or kind == "window":
            if kind == "window" and options["window"]:
                options["window"]._mapped = options["window"]._mapped and state != "hidden"
            return ()
        get = lambda name: options.get("active" + name) if active and options.get("active" + name) else options.get("disabled" + name) if state == "disabled" and options.get("disabled" + name) \
            else options.get(name)
        points = [round(value + (dy if i % 2 else dx), 2) for i, value in enumerate(item.points)]
        if kind == "text":
            font, lines, width, height = self._text_lines(item)
            left, top = self._corner(item, width, height)
            ink, angle, found = color(get("fill")), float(options["angle"] or 0), []
            if ink is None:
                return ()
            for number, line in enumerate(lines):
                if line:
                    start = left + (width - font.width(line)) * {"left": 0, "center": 0.5, "right": 1}[str(options["justify"])]
                    base = top + number * font.line + font.ascent
                    if angle:
                        start, base = self._turn(item, start, base, angle)
                    found.append(["text", clip, round(start + dx, 1), round(base + dy, 1), line, font.css, ink, angle, font.underline])
            return found
        if kind == "image":
            image = image_named(get("image"))
            if image is None or not image.width() or not image._source():
                return ()
            left, top = self._corner(item, image.width(), image.height())
            return (["image", clip, round(left + dx), round(top + dy), image.width(), image.height(), image._source()],)
        dash = options["dash"]
        if dash:
            dash = [int(part) for part in dash.split()] if isinstance(dash, str) and dash.replace(" ", "").isdigit() else [6, 4] if isinstance(dash, str) else [int(part) for part in flatten((dash,))]
            dash = dash * 2 if len(dash) == 1 else dash
        width = float(pixels(get("width") or 0))
        fill = color(get("fill"))
        if fill and options.get("stipple"):
            fill += {"gray12": "20", "gray25": "40", "gray50": "80", "gray75": "c0"}.get(options["stipple"], "80")
        cap = {"projecting": "square"}.get(str(options.get("capstyle")), str(options.get("capstyle") or "butt"))
        if kind == "line":
            if fill is None:
                return ()
            found, width = [], max(1, width)
            arrow = str(options["arrow"])
            if arrow in ("first", "last", "both"):
                shape = options["arrowshape"]
                a, b, c = (pixels(value) for value in (shape.split() if isinstance(shape, str) else shape))
                points = list(points)
                ends = ([(0, 2)] if arrow in ("first", "both") else []) + ([(-2, -4)] if arrow in ("last", "both") else [])
                for tip, before in ends:
                    tx, ty = points[tip], points[tip + 1]
                    length = math.hypot(tx - points[before], ty - points[before + 1]) or 1
                    ux, uy = (tx - points[before]) / length, (ty - points[before + 1]) / length
                    half = c + width / 2
                    found.append(["path", clip, [tx, ty, tx - ux * b - uy * half, ty - uy * b + ux * half, tx - ux * a, ty - uy * a, tx - ux * b + uy * half, ty - uy * b - ux * half],
                                  True, False, fill, None, 0])
                    points[tip], points[tip + 1] = tx - ux * a, ty - uy * a
            smooth = _base.boolean(options["smooth"] or 0)
            found.insert(0, ["path", clip, points, False, smooth, None, fill, width, cap, {"bevel": "bevel", "miter": "miter"}.get(str(options["joinstyle"]), "round"), dash or None])
            return found
        outline = color(get("outline"))
        width = width if outline else 0
        if kind == "polygon":
            return (["path", clip, points, True, _base.boolean(options["smooth"] or 0), fill, outline, width, "butt", {"bevel": "bevel", "miter": "miter"}.get(str(options["joinstyle"]), "round"), dash or None],)
        x1, y1, x2, y2 = points
        if width % 2 == 1:      # sharp edges
            x1, y1, x2, y2 = (round(value) + 0.5 for value in (x1, y1, x2, y2))
        if kind == "rectangle":
            return (["rectangle", clip, x1, y1, x2 - x1, y2 - y1, fill, outline, width, 0, dash or None],)
        if kind == "oval":
            return (["oval", clip, x1, y1, x2 - x1, y2 - y1, fill, outline, width, dash or None],)
        extent = float(options["extent"])
        extent = extent if abs(extent) < 360 else math.copysign(359.999, extent)
        return (["arc", clip, x1, y1, x2 - x1, y2 - y1, float(options["start"]), extent, str(options["style"]), fill, outline, width, dash or None],)

    # Events of the items

    def tag_bind(self, wanted, sequence=None, func=None, add=None):
        return self._bind_to(self._item_bindings.setdefault(str(wanted), {}), sequence, func, add)

    def tag_unbind(self, wanted, sequence, funcid=None):
        self._item_bindings.get(str(wanted), {}).pop(_base.parse_sequence(sequence), None)

    def _item_at(self, x, y):
        x, y, halo = x + self._left, y + self._top, float(self._options["closeenough"])
        for item in reversed(list(self._items.values())):
            if item.kind != "window" and str(item.options["state"]) not in ("hidden", "disabled"):
                left, top, right, bottom = self._box_of(item)
                if left - halo <= x <= right + halo and top - halo <= y <= bottom + halo and self._distance(item, x, y) <= halo:
                    return item.number
        return None

    def _item_event(self, kind, detail, event, number=None):
        item = self._items.get(self._current if number is None else number)
        if item is None:
            return
        for tag in (str(item.number), *item.tags, "all"):
            bindings = self._item_bindings.get(tag)
            if bindings:
                action = _base.best_binding(bindings, kind, detail, event.state, self._times(event), app.history)
                if action:
                    app.run_all(action, event)

    @staticmethod
    def _times(event):
        return app.clicks[4] if event.type in (_base.EventType.ButtonPress, _base.EventType.ButtonRelease) else 1

    def _follow(self, event, x=None, y=None):
        """Finds the item below the pointer. While a button is pressed, it stays the same."""
        if self._held is not None and self._held in self._items:
            return
        self._held = None
        new = self._item_at(event.x, event.y) if x is None else None
        if new != self._current:
            old, self._current = self._current, new
            for number, kind in ((old, "Leave"), (new, "Enter")):
                if number in self._items:
                    self._items[number].drawn = None
                    app.dirty = True
                    if self._item_bindings:
                        self._item_event(kind, None, event, number)

    def _before_event(self, kind, detail, event):
        """The items receive the event before the canvas."""
        if kind in ("Motion", "Enter", "ButtonPress", "ButtonRelease"):
            if kind == "ButtonRelease":
                self._item_event(kind, detail, event)
                self._held = None
                self._follow(event)
                return
            self._follow(event)
        elif kind == "Leave":
            self._held = None
            self._follow(event, x=-1)
            return
        if kind == "ButtonPress":
            self._held = self._current
        if kind in ("Motion", "ButtonPress", "KeyPress", "KeyRelease", "MouseWheel"):
            self._item_event(kind, detail, event)

    # Text inside items

    def insert(self, wanted, index, string):
        for item in self._chosen(wanted):
            if item.kind == "text":
                text = item.options["text"]
                at = len(text) if index in ("end", "insert") else int(index)
                self._configure_item(item, {"text": text[:at] + string + text[at:]})

    def dchars(self, wanted, first, last=None):
        for item in self._chosen(wanted):
            if item.kind == "text":
                text = item.options["text"]
                start = len(text) - 1 if first == "end" else int(first)
                end = start if last is None else len(text) if last == "end" else int(last)
                self._configure_item(item, {"text": text[:max(0, start)] + text[end + 1:]})

    def focus(self, *args):
        if not args:
            self.focus_set()
        return ""

    def postscript(self, *_, **__):
        raise _base.missing("postscript()")


def confined(now, size, start, end):
    """Where the view stays, so as not to leave the scroll region: the same rule as Tk, also when the region is smaller."""
    before, after = now - start, end - (now + size)
    if before < 0 < after:
        return now + min(-before, after)
    if after < 0 < before:
        return now - min(-after, before)
    return now


def inside(points, x, y):
    pairs, result = list(zip(points[::2], points[1::2])), False
    for (x1, y1), (x2, y2) in zip(pairs, [*pairs[1:], pairs[0]]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            result = not result
    return result


def to_segment(x, y, x1, y1, x2, y2):
    length = (x2 - x1) ** 2 + (y2 - y1) ** 2
    t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / length)) if length else 0
    return math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1))


def crosses(a, b, c, d):
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0
