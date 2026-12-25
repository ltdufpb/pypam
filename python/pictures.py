"""What matplotlib and Pillow show: pictures below the terminal, or a live window if the program reacts to the student."""

import importlib.abc
import importlib.util
import io
import json
import os
import sys

import _page

SHARPER = 1.5       # times the resolution of a figure, for the screens of phones


compared_keys = ()      # the ones that functions of the program look for in the events of a window


def install(keys):
    global compared_keys
    compared_keys = keys
    os.environ["MPLBACKEND"] = "module://figure_window"
    sys.meta_path.insert(0, _Finder())


class _Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Changes some modules right after they are imported."""
    CHANGES = {}

    def find_spec(self, name, path, target=None):
        if name not in self.CHANGES:
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(name)
        finally:
            sys.meta_path.insert(0, self)
        if spec is None:
            return None
        load = spec.loader.exec_module

        class Loader(importlib.abc.Loader):
            def create_module(self, spec):
                return None

            def exec_module(self, module):
                load(module)
                _Finder.CHANGES[name](module)

        spec.loader = Loader()
        return spec


def _show(module):
    def show(image, title=None, **_):
        """Shows the image below the terminal."""
        data = io.BytesIO()
        (image if image.mode in ("1", "L", "P", "RGB", "RGBA") else image.convert("RGB")).save(data, "PNG")
        send(data.getvalue())
        return True
    module.show = show


def _tk_images(module):
    """Pillow draws in tkinter through compiled code for Tk, which does not exist here."""
    import tkinter

    class PhotoImage:
        def __init__(self, image=None, size=None, **options):
            if image is None and ("file" in options or "data" in options):
                from PIL import Image
                image = Image.open(options.get("file") or io.BytesIO(options["data"]))
            self.__mode = image if isinstance(image, str) else image.mode
            self.__size = size if isinstance(image, str) else image.size
            self._photo = tkinter.PhotoImage(width=self.__size[0], height=self.__size[1])
            self.tk = self._photo.tk
            if not isinstance(image, str):
                self.paste(image)

        def __str__(self):
            return str(self._photo)

        def width(self):
            return self.__size[0]

        def height(self):
            return self.__size[1]

        def paste(self, image, *_):
            self._photo._pixels, self._photo._address = bytearray(image.convert("RGBA").resize(self.__size).tobytes()), None
            tkinter.app.dirty = True

    module.PhotoImage = PhotoImage
    module.getimage = lambda photo: __import__("PIL.Image").Image.frombytes("RGBA", (photo.width(), photo.height()), bytes(photo._photo._pixels))


_Finder.CHANGES.update({"PIL.ImageShow": _show, "PIL.ImageTk": _tk_images})


def send(data):
    _page.send_picture(data, "png")


def post(**message):
    _page.post(json.dumps(message))
