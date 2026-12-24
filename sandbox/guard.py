"""Refuses, while a program runs, to start other programs or load native code.

Python itself reports these operations (sys.addaudithook), so it does not matter how the
program wrote them, and Python has no way to remove the hook. Native code of the scientific
packages is not observed: the limits of the container are what always holds.
"""

import sys


def install(*folders):
    """After this call. `folders` have the student's code."""
    import os

    getframe, join = sys._getframe, os.path.join
    folders = tuple(join(folder, "") for folder in folders)

    def allowed(program):
        # The solvers used by PuLP and the virtual screen of turtle.
        return program in ("/usr/bin/cbc", "/usr/bin/glpsol", "/usr/bin/Xvfb")

    def from_student():
        """Whether the student's code asked for it, and not a package."""
        frame = getframe(2)
        while frame is not None:
            name = frame.f_code.co_filename
            if name.startswith(folders):
                return True
            if not name.startswith("<frozen") and "/ctypes/" not in name:
                return False
            frame = frame.f_back
        return False

    def refuse():
        raise PermissionError("[Código Bloqueado] Operação não permitida neste ambiente.")

    def hook(event, arguments):
        if event in ("os.system", "os.exec", "os.fork", "os.forkpty", "pty.spawn", "os.startfile"):
            refuse()
        elif event == "subprocess.Popen":
            program = arguments[0]
            # PuLP gives only the name. fork_exec, below, checks where it is found.
            if program not in ("cbc", "glpsol", "Xvfb") and not allowed(program):
                refuse()
        elif event == "os.posix_spawn":
            if not allowed(os.fspath(arguments[0])):
                refuse()
        elif event == "import":
            if arguments[0] in ("ctypes", "_ctypes", "_posixsubprocess") and from_student():
                refuse()
        elif event.startswith("ctypes.") or event == "object.__setattr__" and arguments[1:2] == ("__code__",):
            if from_student():
                refuse()

    # The only way to start a program that Python does not report.
    import _posixsubprocess

    original = _posixsubprocess.fork_exec

    def fork_exec(arguments, programs, *rest):
        programs = [program for program in programs if allowed(os.fsdecode(program))]
        if not programs:
            refuse()
        return original(arguments, programs, *rest)

    _posixsubprocess.fork_exec = fork_exec
    if "subprocess" in sys.modules:
        sys.modules["subprocess"]._fork_exec = fork_exec
    sys.addaudithook(hook)
