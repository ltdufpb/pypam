"""PhotoImage: reads PNG and GIF, and changes their pixels."""

import base64
import os
import struct
import zlib

from . import _base
from ._base import TclError, app, color


def png(width, height, pixels):
    """A PNG from RGBA pixels."""
    rows = b"".join(b"\0" + bytes(pixels[y * width * 4:(y + 1) * width * 4]) for y in range(height))
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 1)) + part(b"IEND", b"")


def read_png(data):
    width, height, depth, kind, _, _, interlaced = struct.unpack(">IIBBBBB", data[16:29])
    if interlaced:
        raise TclError("o PyPAM 2 não lê os pixels de PNG entrelaçado")
    at, packed, palette, transparent = 8, b"", b"", b""
    while at < len(data):
        size, name = struct.unpack(">I4s", data[at:at + 8])
        content = data[at + 8:at + 8 + size]
        at += size + 12
        if name == b"IDAT":
            packed += content
        elif name == b"PLTE":
            palette = content
        elif name == b"tRNS":
            transparent = content
        elif name == b"IEND":
            break
    raw = zlib.decompress(packed)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind]
    step, stride = max(1, channels * depth // 8), (width * channels * depth + 7) // 8
    rows, previous, at = [], bytearray(stride), 0
    for _ in range(height):
        method, row = raw[at], bytearray(raw[at + 1:at + 1 + stride])
        at += stride + 1
        if method == 1:
            for i in range(step, stride):
                row[i] = (row[i] + row[i - step]) & 255
        elif method == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, previous))
        elif method == 3:
            for i in range(stride):
                row[i] = (row[i] + (((row[i - step] if i >= step else 0) + previous[i]) >> 1)) & 255
        elif method == 4:
            for i in range(stride):
                a, b, c = row[i - step] if i >= step else 0, previous[i], previous[i - step] if i >= step else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(row)
        previous = row
    if depth == 16:
        rows = [row[::2] for row in rows]
    elif depth < 8:
        mask, scale = (1 << depth) - 1, 1 if kind == 3 else 255 // ((1 << depth) - 1)
        rows = [bytearray(((row[x * depth // 8] >> (8 - depth - x * depth % 8)) & mask) * scale for x in range(width)) for row in rows]
    pixels = bytearray(width * height * 4)
    flat = b"".join(rows)
    if kind == 6:
        pixels[:] = flat
    elif kind == 2:
        for channel in range(3):
            pixels[channel::4] = flat[channel::3]
        pixels[3::4] = b"\xff" * (width * height)
    elif kind in (0, 4):
        gray = flat if kind == 0 else flat[::2]
        for channel in range(3):
            pixels[channel::4] = gray
        pixels[3::4] = flat[1::2] if kind == 4 else b"\xff" * (width * height)
    else:
        for channel in range(3):
            pixels[channel::4] = flat.translate(palette[channel::3].ljust(256, b"\0"))
        pixels[3::4] = flat.translate(transparent.ljust(256, b"\xff"))
    return width, height, pixels


def read_gif(data, wanted=0):
    width, height, flags = struct.unpack("<HHB", data[6:11])
    at, shared = 13, None
    if flags & 0x80:
        size = 3 << ((flags & 7) + 1)
        shared, at = data[at:at + size], at + size
    pixels, clear, dispose, number, before = bytearray(width * height * 4), None, 0, 0, None

    def blocks(at):
        parts = []
        while data[at]:
            parts.append(data[at + 1:at + 1 + data[at]])
            at += data[at] + 1
        return b"".join(parts), at + 1

    while at < len(data):
        kind = data[at]
        if kind == 0x21:
            label = data[at + 1]
            content, at = blocks(at + 2)
            if label == 0xF9:
                clear, dispose = content[3] if content[0] & 1 else None, (content[0] >> 2) & 7
        elif kind == 0x2C:
            left, top, wide, high, flags = struct.unpack("<HHHHB", data[at + 1:at + 10])
            at, palette = at + 10, shared
            if flags & 0x80:
                size = 3 << ((flags & 7) + 1)
                palette, at = data[at:at + size], at + size
            minimum = data[at]
            content, at = blocks(at + 1)
            indexes = lzw(content, minimum, wide * high)
            before = bytes(pixels) if dispose == 3 else None
            lines = [*range(0, high, 8), *range(4, high, 8), *range(2, high, 4), *range(1, high, 2)] if flags & 0x40 else range(high)
            for source, y in enumerate(lines):
                for x in range(wide):
                    index = indexes[source * wide + x] if source * wide + x < len(indexes) else 0
                    if index != clear and top + y < height and left + x < width:
                        place = ((top + y) * width + left + x) * 4
                        pixels[place:place + 4] = palette[index * 3:index * 3 + 3] + b"\xff"
            if number == wanted:
                return width, height, pixels
            number += 1
            if dispose == 2:
                for y in range(top, min(height, top + high)):
                    pixels[(y * width + left) * 4:(y * width + min(width, left + wide)) * 4] = bytes((min(width, left + wide) - left) * 4)
            elif before:
                pixels = bytearray(before)
        else:
            break
    raise TclError("no image data for this index")


def lzw(data, minimum, size):
    clear, end, output = 1 << minimum, (1 << minimum) + 1, bytearray()
    start = [bytes([i]) for i in range(clear)] + [b"", b""]
    table, width, bits, count, last = list(start), minimum + 1, 0, 0, None
    for byte in data:
        bits |= byte << count
        count += 8
        while count >= width:
            code = bits & ((1 << width) - 1)
            bits >>= width
            count -= width
            if code == clear:
                table, width, last = list(start), minimum + 1, None
                continue
            if code == end or len(output) >= size:
                return output
            if last is None:
                entry = table[code]
            else:
                entry = table[code] if code < len(table) else last + last[:1]
                if len(table) < 4096:
                    table.append(last + entry[:1])
                    if len(table) == 1 << width and width < 12:
                        width += 1
            output += entry
            last = entry
    return output


class Image:
    _count = 0

    def __init__(self, name=None, master=None):
        if master is None and app.default_root is None:
            raise RuntimeError("Too early to create image: no default root window")
        Image._count += 1
        self.name, self.tk = name or f"pyimage{Image._count}", _base.tk_commands
        self._width, self._height, self._pixels, self._address = 0, 0, None, None
        images[self.name] = self

    def __str__(self):
        return self.name

    def __getitem__(self, name):
        return self.cget(name)

    def __setitem__(self, name, value):
        self.configure(**{name: value})

    def width(self):
        return self._width

    def height(self):
        return self._height

    def type(self):
        return "photo"


class PhotoImage(Image):
    def __init__(self, name=None, cnf=None, master=None, **options):
        super().__init__(name, master)
        self._options = {"file": "", "data": "", "format": "", "width": 0, "height": 0, "gamma": 1.0, "palette": ""}
        self.configure(**{**(cnf or {}), **options})

    def configure(self, **options):
        self._options.update({name: value for name, value in options.items() if value is not None})
        file, data = self._options["file"], self._options["data"]
        if "file" in options and file:
            try:
                with open(file, "rb") as opened:
                    self._read(opened.read(), os.fspath(file))
            except OSError as error:
                raise TclError(f'couldn\'t open "{file}": {"no such file or directory" if isinstance(error, FileNotFoundError) else error.strerror}') from None
        elif "data" in options and data:
            data = data.encode() if isinstance(data, str) else bytes(data)
            if not data.startswith((b"\x89PNG", b"GIF8", b"P5", b"P6")):
                data = base64.b64decode(data)
            self._read(data, "data")
        elif "width" in options or "height" in options:
            self._width, self._height = _base.whole(self._options["width"]), _base.whole(self._options["height"])
            self._pixels = bytearray(self._width * self._height * 4)
            self._address = None
        app.layout = app.dirty = True

    config = configure

    def cget(self, name):
        return self._options[name]

    def _read(self, data, name):
        self._data, self._pixels, self._index = data, None, 0
        if data.startswith(b"\x89PNG"):
            self._width, self._height = struct.unpack(">II", data[16:24])
            self._address = "data:image/png;base64," + base64.b64encode(data).decode()
        elif data.startswith(b"GIF8"):
            parts = str(self._options["format"]).split()
            self._index = int(parts[parts.index("-index") + 1]) if "-index" in parts else 0
            self._width, self._height = struct.unpack("<HH", data[6:10])
            self._address = None    # the browser would animate it
            self._open()
        elif data.startswith((b"P5", b"P6")):
            parts = data.split(None, 4)
            self._width, self._height, body = int(parts[1]), int(parts[2]), data[len(data) - int(parts[1]) * int(parts[2]) * (3 if data[1:2] == b"6" else 1):]
            self._pixels = bytearray(b"\xff" * (self._width * self._height * 4))
            for channel in range(3):
                self._pixels[channel::4] = body[channel::3] if data[1:2] == b"6" else body
            self._address = None
        else:
            raise TclError(f'couldn\'t recognize data in image file "{name}"')

    def _open(self):
        """The pixels, when the program changes or reads them."""
        if self._pixels is None:
            *_, self._pixels = read_png(self._data) if self._data.startswith(b"\x89PNG") else read_gif(self._data, self._index)
        return self._pixels

    def _source(self):
        if self._address is None and self._width and self._height:
            self._address = "data:image/png;base64," + base64.b64encode(png(self._width, self._height, self._open())).decode()
        return self._address

    def _made(self, width, height, pixels):
        image = PhotoImage(master=app.default_root)
        image._width, image._height, image._pixels, image._address = width, height, pixels, None
        return image

    def blank(self):
        self._pixels, self._address = bytearray(self._width * self._height * 4), None
        app.dirty = True

    def copy(self, **_):
        return self._made(self._width, self._height, bytearray(self._open()))

    def subsample(self, x, y="", **_):
        y = y or x
        pixels, row = self._open(), self._width * 4
        rows = []
        for line in range(0, self._height, y):
            source = pixels[line * row:(line + 1) * row]
            result = bytearray(((self._width + x - 1) // x) * 4)
            for channel in range(4):
                result[channel::4] = source[channel::4 * x]
            rows.append(result)
        return self._made((self._width + x - 1) // x, len(rows), bytearray().join(rows))

    def zoom(self, x, y="", **_):
        y = y or x
        pixels, row = self._open(), self._width * 4
        rows = []
        for line in range(self._height):
            source, result = pixels[line * row:(line + 1) * row], bytearray(row * x)
            for channel in range(4):
                for time in range(x):
                    result[channel + 4 * time::4 * x] = source[channel::4]
            rows += [result] * y
        return self._made(self._width * x, self._height * y, bytearray().join(rows))

    def get(self, x, y):
        if not (0 <= x < self._width and 0 <= y < self._height):
            raise TclError(f"{self.name} get: coordinates out of range")
        place = (int(y) * self._width + int(x)) * 4
        return tuple(self._open()[place:place + 3])

    def _grow(self, width, height):
        if width > self._width or height > self._height:
            if self._pixels is None and not self._width:
                self._pixels = bytearray()
            old, old_width, old_height = self._open(), self._width, self._height
            self._width, self._height = max(width, old_width), max(height, old_height)
            self._pixels = bytearray(self._width * self._height * 4)
            for y in range(old_height):
                self._pixels[y * self._width * 4:(y * self._width + old_width) * 4] = old[y * old_width * 4:(y + 1) * old_width * 4]
            app.layout = True

    def put(self, data, to=None, **_):
        if isinstance(data, str):
            text = data.strip()
            rows = [part.split() for part in text.replace("}", "").split("{") if part.strip()] if "{" in text else [text.split()]
        else:
            rows = [row.split() if isinstance(row, str) else list(row) for row in data]
        values = [[bytes.fromhex(color(value)[1:]) + b"\xff" for value in row] for row in rows]
        x, y, *end = to or (0, 0)
        width, height = (end[0] - x, end[1] - y) if end else (len(values[0]), len(values))
        self._grow(x + width, y + height)
        pixels = self._open()
        for line in range(height):
            row = values[line % len(values)]
            line_data = b"".join((row * (width // len(row) + 1))[:width]) if len(row) < width else b"".join(row[:width])
            place = ((y + line) * self._width + x) * 4
            pixels[place:place + width * 4] = line_data
        self._address = None
        app.dirty = True

    def transparency_get(self, x, y):
        return not self._open()[(y * self._width + x) * 4 + 3]

    def transparency_set(self, x, y, value):
        self._open()[(y * self._width + x) * 4 + 3] = 0 if value else 255
        self._address, app.dirty = None, True

    def write(self, filename, format=None, from_coords=None, **_):
        with open(filename, "wb") as file:
            file.write(png(self._width, self._height, self._open()))


class BitmapImage(Image):
    def __init__(self, name=None, cnf=None, master=None, **options):
        super().__init__(name, master)
        raise _base.missing("BitmapImage")


images = {}


def image_named(value):
    if not value:
        return None
    if isinstance(value, Image):
        return value
    if hasattr(value, "_photo"):        # from Pillow
        return value._photo
    found = images.get(str(value))
    if found is None:
        raise TclError(f'image "{value}" doesn\'t exist')
    return found
