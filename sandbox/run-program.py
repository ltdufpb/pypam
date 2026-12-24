"""Runs the student's program inside the container, with the terminal as its input and output.

Through the channel, it receives the files and reports what the terminal does not show: the
lines typed, the pictures and the files that the program saved.
"""

import atexit
import builtins
import os
import random
import signal
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "/app"

import channel
import guard


def print_error(error):
    """What Python prints, without the lines of this script."""
    import traceback

    def clean(report):
        while report is not None:
            if report.stack:
                report.stack = traceback.StackSummary.from_list(
                    [item for item in report.stack if os.path.dirname(item.filename) != HERE and not item.filename.startswith("<frozen")])
            clean(report.__cause__)
            report = report.__context__

    report = traceback.TracebackException.from_exception(error)
    clean(report)
    sys.stdout.flush()
    print("".join(report.format()), end="", file=sys.stderr, flush=True)


def saved_state():
    """Size and time of each file, to know which ones the program changes."""
    found = {}
    for item in os.scandir(FOLDER):
        if item.is_file(follow_symlinks=False):
            state = item.stat()
            found[item.name] = state.st_size, state.st_mtime_ns
    return found


def main():
    signal.signal(signal.SIGINT, signal.SIG_IGN)       # Ctrl+C is for the program
    talk = channel.Channel()
    request = talk.receive(FOLDER)
    os.chdir(FOLDER)
    path = os.path.join(FOLDER, request["name"])
    before = saved_state()
    drawings = None

    if request["pictures"]:
        import live_pictures
        drawings = live_pictures.prepare(FOLDER, request["modules"], talk, request["interval"], request["most"])

    owner = os.getpid()

    def finish():
        """At the end, after the program's own threads and exit functions."""
        if os.getpid() != owner:
            return
        try:
            if drawings:
                drawings.finish()
            for name, state in saved_state().items():
                if before.get(name) != state:
                    talk.send_file(name, os.path.join(FOLDER, name))
            talk.send("done")
        except OSError:
            pass        # PyPAM is no longer listening

    def stop(*_):
        finish()
        os._exit(143)

    atexit.register(finish)
    signal.signal(signal.SIGTERM, stop)

    read = builtins.input

    def reported_input(prompt="", /):
        if drawings:
            drawings.before_input()
        line = read(prompt)
        talk.send("input", line=line)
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
    sys.path[0] = FOLDER
    if drawings:
        sys.path.append(HERE)       # matplotlib loads live_window from here
    for name in ("channel", "guard"):
        del sys.modules[name]       # the student may have files with these names
    random.seed(request["seed"])
    guard.install(FOLDER)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    # This script already uses two of the levels of recursion.
    sys.setrecursionlimit(sys.getrecursionlimit() + 2)
    try:
        exec(compile(source, path, "exec", dont_inherit=True), module.__dict__)
    except SystemExit:
        raise
    except KeyboardInterrupt as error:
        print_error(error)
        sys.exit(130)
    except BaseException as error:
        print_error(error)
        sys.exit(1)


main()
