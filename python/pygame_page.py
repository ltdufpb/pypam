"""Makes pygame look at the page's events when the program asks for them.

SDL does the rest: see web/dom.js. pygame is patched right after its import, so programs notice nothing.
"""
import functools
import importlib.abc
import importlib.util
import json
import os
import sys


def install(page, look, keys):
    """look: function called often, to send saved files. keys: the ones that the program uses."""
    os.environ["SDL_RENDER_DRIVER"] = "software"    # without WebGL
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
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


def _patch(pygame, page, look, keys):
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

    set_mode = display.set_mode

    @functools.wraps(set_mode)
    def without_opengl(size=(0, 0), flags=0, *args, **kwargs):
        if flags & pygame.OPENGL:
            raise pygame.error("O PyPAM 2 não tem OpenGL (gráficos 3D da placa de vídeo).")
        page.post(json.dumps({"type": "keys", "keys": keys}))
        # A window here always fits the page.
        return set_mode(size, flags & ~pygame.RESIZABLE, *args, **kwargs)
    display.set_mode = without_opengl
