"""Makes pygame look at the page's events when the program asks for them.

SDL does the rest: see web/dom.js. pygame is patched right after its import, so programs notice nothing.
"""
import functools
import importlib.abc
import importlib.util
import json
import os
import sys
import types
import warnings

OTHER_IMAGES = (".webp", ".avif", ".tif", ".tiff")      # pygame reads them here with the help of Pillow


def install(page, look, keys):
    """look: function called often, to send saved files. keys: the ones that the program uses."""
    os.environ["SDL_RENDER_DRIVER"] = "software"    # without WebGL
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    # There are no system fonts and no graphics card, and the student can do nothing about it.
    for message in ("The system font", "no fast renderer"):
        warnings.filterwarnings("ignore", message)
    sys.meta_path.insert(0, _Finder(page, look, keys))


class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self, *settings):
        self.settings = settings

    def find_spec(self, name, path=None, target=None):
        if name != "pygame":
            return None
        sys.meta_path.remove(self)
        spec = importlib.util.find_spec(name)
        if spec is not None:
            run = spec.loader.exec_module

            def exec_module(module):
                run(module)
                _patch(module, *self.settings)
            spec.loader.exec_module = exec_module
        return spec


def _register(module):
    """This version of pygame has its modules built in, and forgets to register one that looks for itself."""
    import ctypes
    python = ctypes.pythonapi
    python.PyModule_GetDef.restype = python.PyState_FindModule.restype = ctypes.c_void_p
    python.PyModule_GetDef.argtypes = [ctypes.py_object]
    python.PyState_FindModule.argtypes = [ctypes.c_void_p]
    python.PyState_AddModule.argtypes = [ctypes.py_object, ctypes.c_void_p]
    definition = python.PyModule_GetDef(module)
    if definition and not python.PyState_FindModule(definition):
        python.PyState_AddModule(module, definition)


def _patch(pygame, page, look, keys):
    if "pygame._freetype" in sys.modules:
        _register(sys.modules["pygame._freetype"])
    event, display, now = pygame.event, pygame.display, pygame.time.get_ticks
    sleep, post = page.sleep, event.post
    timers = {}  # Event type: [event, interval, repetitions left or 0, next time]

    def pump():
        page.pump()
        look()
        if page.asked_to_close():
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        for kind, timer in list(timers.items()):
            to_post, interval, left, due = timer
            # A slow program finds several of the same event, as on a computer, but not without limit.
            for _ in range(min(100, (now() - due) // interval + 1)):
                post(pygame.event.Event(to_post.type, to_post.dict))
                timer[3] += interval
                if left:
                    left = timer[2] = left - 1
                    if not left:
                        del timers[kind]
                        break
            timer[3] = max(timer[3], now() - interval)

    def set_timer(event, millis, loops=0):
        """Posts an event every given number of milliseconds."""
        if isinstance(event, int):
            event = pygame.event.Event(event)
        timers.pop(event.type, None)
        if millis > 0:
            timers[event.type] = [event, millis, loops, now() + millis]
    pygame.time.set_timer = set_timer

    def pumping(function):
        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            pump()
            return function(*args, **kwargs)
        return wrapper

    for name in ("get", "poll", "peek", "pump", "clear"):
        setattr(event, name, pumping(getattr(event, name)))
    for name in ("flip", "update"):
        setattr(display, name, pumping(getattr(display, name)))
    poll = event.poll

    def wait(timeout=0):
        """Waits for an event without keeping the processor busy."""
        end = now() + timeout
        while True:
            found = poll()
            if found.type != pygame.NOEVENT:
                return found
            left = end - now() if timeout > 0 else 1000
            if left <= 0:
                return found
            sleep(min([left] + [max(0, timer[3] - now()) for timer in timers.values()]), True)
    event.wait = wait

    def initializing(function):
        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            for name in ("SDL_VIDEODRIVER", "SDL_AUDIODRIVER"):     # programs may ask for one that does not exist here
                os.environ.pop(name, None)
            result = function(*args, **kwargs)
            if "pygame.freetype" in sys.modules:
                pygame.freetype.init()
            return result
        return wrapper
    pygame.init, display.init = initializing(pygame.init), initializing(display.init)

    def loading(function):
        @functools.wraps(function)
        def load(file, namehint=""):
            try:
                return function(file, namehint)
            except pygame.error as error:
                if "Unsupported image format" not in str(error):
                    raise
                try:
                    from PIL import Image
                    if hasattr(file, "seek"):
                        file.seek(0)
                    with Image.open(file) as image:
                        mode = "RGBA" if image.has_transparency_data else "RGB"
                        return pygame.image.frombytes(image.convert(mode).tobytes(), image.size, mode)
                except (ImportError, OSError):
                    raise error from None
        return load
    pygame.image.load, pygame.image.load_extended = loading(pygame.image.load), loading(pygame.image.load_extended)
    pygame.scrap = sys.modules["pygame.scrap"] = _clipboard()

    set_mode = display.set_mode

    @functools.wraps(set_mode)
    def without_opengl(size=(0, 0), flags=0, *args, **kwargs):
        if flags & pygame.OPENGL:
            raise pygame.error("O PyPAM 2 não tem OpenGL (gráficos 3D da placa de vídeo).")
        page.post(json.dumps({"type": "keys", "keys": keys}))
        # A window here always fits the page.
        return set_mode(size, flags & ~pygame.RESIZABLE, *args, **kwargs)
    display.set_mode = without_opengl


def _clipboard():
    """pygame.scrap, with a clipboard that only the program sees."""
    scrap, kept = types.ModuleType("pygame.scrap"), {}
    text = "text/plain;charset=utf-8"

    def get_text():
        return kept.get(text, kept.get("text/plain", b"")).decode("utf-8", "replace")
    scrap.__dict__.update(
        init=lambda: None, get_init=lambda: True, set_mode=lambda mode: None, get=kept.get, put=kept.__setitem__, get_types=lambda: list(kept),
        contains=lambda kind: kind in kept, lost=lambda: False, owned=lambda: True, get_text=get_text, has_text=lambda: bool(get_text()),
        put_text=lambda value: kept.__setitem__(text, value.encode()))
    return scrap
