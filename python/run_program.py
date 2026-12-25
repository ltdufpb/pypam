"""Runs the student's program, with the terminal of the page as its input and output.

Reports to the page what the terminal does not show: the lines typed, the pictures and the files saved.
"""

import atexit
import builtins
import io
import json
import os
import random
import signal
import sys
import time
import types

import _page
import imports
import pygame_page

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "/app"
CHECK_FILES = 2     # seconds between looking for files saved by a program that is still running


class Stopped(BaseException):
    """The student left the program."""


def print_error(error):
    """What Python prints, without the lines of PyPAM."""
    import traceback

    def clean(report):
        while report is not None:
            if report.stack:
                report.stack = traceback.StackSummary.from_list(
                    [item for item in report.stack if not item.filename.startswith((HERE, "<frozen", "/lib/python314.zip/_pyodide"))])
            clean(report.__cause__)
            report = report.__context__

    report = traceback.TracebackException.from_exception(error)
    clean(report)
    sys.stdout.flush()
    print("".join(report.format()), end="", file=sys.stderr, flush=True)


class Files:
    """Sends to the page the files that the program creates or changes."""

    def __init__(self):
        self.seen, self.looked = self.state(), time.monotonic()

    def state(self):
        found, folders = {}, [FOLDER]
        while folders:
            for item in os.scandir(folders.pop()):
                if item.is_dir(follow_symlinks=False):
                    if item.name != "__pycache__":
                        folders.append(item.path)
                elif item.is_file(follow_symlinks=False):
                    state = item.stat()
                    found[item.path] = state.st_size, state.st_mtime_ns
        return found

    def send(self):
        now = self.state()
        for path, state in now.items():
            if self.seen.get(path) != state:
                with open(path, "rb") as file:
                    _page.send_file(os.path.relpath(path, FOLDER), file.read())
        self.seen, self.looked = now, time.monotonic()

    def look(self):
        if time.monotonic() - self.looked > CHECK_FILES:
            self.send()


def packages_for(name, known):
    """The packages, among the known ones, that a program and the student's own modules import."""
    known = json.loads(known)
    found = {known[module] for module in imports.used_by(os.path.join(FOLDER, name)) if module in known}
    if "pygame-ce" in found and any(file.lower().endswith(pygame_page.OTHER_IMAGES) for _, _, files in os.walk(FOLDER) for file in files):
        found.add(known["PIL"])
    return json.dumps(sorted(found))


def prepare_terminal():
    """Shows each text as soon as it is printed, as `python -u` does."""
    def output(number, errors):
        return io.TextIOWrapper(open(number, "wb", buffering=0, closefd=False), "utf-8", errors, newline="\n", write_through=True)
    sys.stdout, sys.stderr = output(1, "replace"), output(2, "backslashreplace")
    sys.stdin = open(0, encoding="utf-8", errors="surrogateescape", closefd=False)
    sys.__stdout__, sys.__stderr__, sys.__stdin__ = sys.stdout, sys.stderr, sys.stdin


def show_windows():
    """Before the program stops for a while, the page must have everything that it drew."""
    window = sys.modules.get("tkinter")
    if window and hasattr(window, "_flush"):
        window._flush()


def prepare_modules(files, name):
    def sleep(seconds, /):
        """Suspends the execution for a number of seconds, which may have decimals."""
        if seconds < 0:
            raise ValueError("sleep length must be non-negative")
        show_windows()
        _page.sleep(float(seconds) * 1000)
        files.look()
    time.sleep = sleep

    import threading

    def start(self):
        raise RuntimeError("O PyPAM 2 não executa threads (módulo threading).")
    threading.Thread.start = start

    import event_loop
    event_loop.install()
    import pictures
    pictures.install(imports.compared_keys(os.path.join(FOLDER, name)))
    pygame_page.install(_page, files.look, imports.keys_used(os.path.join(FOLDER, name)))


def run(request):
    """Runs a program and returns its exit code."""
    request = json.loads(request)
    path = os.path.join(FOLDER, request["name"])
    folder = os.path.dirname(path)
    os.chdir(folder)
    prepare_terminal()
    files = Files()
    prepare_modules(files, request["name"])

    read = builtins.input

    def reported_input(prompt="", /):
        files.look()
        show_windows()
        line = read(prompt)
        _page.post(json.dumps({"type": "input", "line": line}))
        return line
    builtins.input = reported_input

    with open(path, "rb") as file:
        source = file.read()
    module = types.ModuleType("__main__")
    module.__file__ = path
    module.__cached__ = None
    module.__builtins__ = builtins
    sys.modules["__main__"] = module
    sys.argv = [path]
    sys.path[:] = [folder] + [item for item in sys.path if item not in ("", HERE)] + [HERE]
    for hidden in ("event_loop", "imports", "run_program", "pygame_page"):
        sys.modules.pop(hidden, None)       # the student may have files with these names
    random.seed(request["seed"])

    def stop(*_):
        raise Stopped
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, signal.default_int_handler)

    # PyPAM's own functions use some of the levels of recursion.
    sys.setrecursionlimit(sys.getrecursionlimit() + 3)
    code = execute(lambda: exec(compile(source, path, "exec", dont_inherit=True), module.__dict__))
    if code != 143:
        code = execute(atexit._run_exitfuncs) or code
    try:
        show_windows()
        sys.stdout.flush()
        files.send()
    except Stopped:
        files.send()
    return code


def record(request):
    """Records a program for the step-by-step view."""
    import replay_program
    prepare_terminal()
    return execute(lambda: replay_program.record(json.loads(request)))


def execute(action):
    try:
        action()
        return 0
    except Stopped:
        return 143
    except SystemExit as error:
        if error.code is None:
            return 0
        if isinstance(error.code, int):
            return error.code & 255
        print(error.code, file=sys.stderr, flush=True)
        return 1
    except KeyboardInterrupt as error:
        print_error(error)
        return 130
    except BaseException as error:
        print_error(error)
        return 1
