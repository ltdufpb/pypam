"""Fonts with a name, which can change after they are in use."""

from . import _base

NORMAL, ROMAN, BOLD, ITALIC = "normal", "roman", "bold", "italic"


def nametofont(name, root=None):
    return Font(name=name, exists=True)


class Font:
    _count = 0

    def __init__(self, root=None, font=None, name=None, exists=False, **options):
        Font._count += 1
        self.name = name or f"font{Font._count}"
        face = _base.face(font or (name if exists else "TkDefaultFont"))
        self._own = {"family": face.family, "size": face.size, "weight": "bold" if "bold" in face.styles else "normal", "slant": "italic" if "italic" in face.styles else "roman",
                     "underline": int(face.underline), "overstrike": int(face.overstrike)}
        _base.known_fonts[self.name] = self
        self.configure(**options)

    def _parts(self):
        own = self._own
        styles = [word for word, on in (("bold", own["weight"] == "bold"), ("italic", own["slant"] == "italic"), ("underline", own["underline"]), ("overstrike", own["overstrike"])) if on]
        return (own["family"], own["size"], *styles)

    def __str__(self):
        return self.name

    def __eq__(self, other):
        return isinstance(other, Font) and self.name == other.name

    __hash__ = object.__hash__

    def configure(self, **options):
        if not options:
            return dict(self._own)
        self._own.update(options)
        _base.app.layout = _base.app.dirty = True

    config = configure

    def cget(self, option):
        return self._own[option]

    __getitem__ = cget

    def __setitem__(self, option, value):
        self.configure(**{option: value})

    def actual(self, option=None, displayof=None):
        return self._own[option] if option else dict(self._own)

    def copy(self):
        return Font(font=self)

    def measure(self, text, displayof=None):
        return round(_base.face(self).width(str(text)))

    def metrics(self, *options, **_):
        face = _base.face(self)
        values = {"ascent": face.ascent, "descent": face.descent, "linespace": face.line, "fixed": int("mono" in face.css)}
        return values[options[0]] if options else values


def families(root=None, displayof=None):
    return ("Arial", "Comic Sans MS", "Courier", "Courier New", "Georgia", "Helvetica", "Times", "Times New Roman", "Verdana")


def names(root=None):
    return ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont")
