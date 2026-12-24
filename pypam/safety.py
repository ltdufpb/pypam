"""Checks a program before it runs, refuses forbidden operations with a clear message, and chooses its image.

This check reads the text of the program, and Python has ways to hide what it does from any
such check. The same operations are refused again while the program runs (sandbox/guard.py),
and the container limits whatever gets past both.
"""

import ast
import sys

from . import config

_FORBIDDEN_MODULES = frozenset({"subprocess", "ctypes", "importlib", "multiprocessing", "_ctypes", "_posixsubprocess", "pty"})
_FORBIDDEN_BUILTINS = frozenset({"eval", "exec", "compile", "__import__"})
_FORBIDDEN_ATTRS = frozenset(
    {
        "system",
        "popen",
        "execl",
        "execle",
        "execlp",
        "execlpe",
        "execv",
        "execve",
        "execvp",
        "execvpe",
        "spawnl",
        "spawnle",
        "spawnlp",
        "spawnlpe",
        "spawnv",
        "spawnve",
        "spawnvp",
        "spawnvpe",
        "posix_spawn",
        "posix_spawnp",
        "__subclasses__",
    }
)


def check_code_safety(code: str) -> str | None:
    """
    AST-based pre-execution check. Returns a Portuguese error string if
    dangerous patterns are found, or None if code appears safe.
    SyntaxErrors pass through so Python reports them naturally.

    """
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return None  # Let the container report syntax errors naturally

    for node in ast.walk(tree):
        # import subprocess / import ctypes / import importlib
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in _FORBIDDEN_MODULES:
                    return (
                        f"[Código Bloqueado] Uso do módulo '{root}' "
                        "não é permitido neste ambiente."
                    )

        # from subprocess import run
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root = node.module.split(".")[0]
                if root in _FORBIDDEN_MODULES:
                    return (
                        f"[Código Bloqueado] Uso do módulo '{root}' "
                        "não é permitido neste ambiente."
                    )
            # from os import system
            for alias in node.names:
                if alias.name in _FORBIDDEN_ATTRS:
                    return (
                        f"[Código Bloqueado] Uso de '{alias.name}' "
                        "não é permitido neste ambiente."
                    )

        # __import__(...) / eval(...) / exec(...) / compile(...)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in _FORBIDDEN_BUILTINS:
                    return (
                        f"[Código Bloqueado] Chamada à função '{node.func.id}' "
                        "não é permitida neste ambiente."
                    )
                # getattr(os, "system")
                for value in node.args[1:2] if node.func.id == "getattr" else ():
                    if isinstance(value, ast.Constant) and value.value in _FORBIDDEN_ATTRS:
                        return (
                            f"[Código Bloqueado] Uso de '{value.value}' "
                            "não é permitido neste ambiente."
                        )
            # os.system(...) / os.popen(...) / x.__subclasses__() / etc.
            elif isinstance(node.func, ast.Attribute):
                if node.func.attr in _FORBIDDEN_ATTRS:
                    return (
                        f"[Código Bloqueado] Uso de '{node.func.attr}' "
                        "não é permitido neste ambiente."
                    )

        # x.__subclasses__ (reference without call)
        elif isinstance(node, ast.Attribute):
            if node.attr in _FORBIDDEN_ATTRS:
                return (
                    f"[Código Bloqueado] Uso de '{node.attr}' "
                    "não é permitido neste ambiente."
                )

    return None


# --- MODULES OF THE PROGRAM AND CHOICE OF THE IMAGE ---

# In the standard library, but they need the virtual screen of the heavy image.
WINDOW_MODULES = frozenset({"turtle", "tkinter"})


def imported_modules(code: str) -> set[str]:
    """First part of the names that a program imports."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return set()
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split(".")[0])
    return found


def follow_imports(code: str, files: dict[str, bytes]) -> tuple[dict[str, str], set[str]]:
    """The student's own modules that a program uses, directly or not, and the names of the others."""
    own, others, queue = {}, set(), [code]
    while queue:
        for module in imported_modules(queue.pop()):
            name = f"{module}.py"
            if name not in files:
                others.add(module)
            elif name not in own:
                own[name] = files[name].decode("utf-8", errors="replace")
                queue.append(own[name])
    return own, others


def heavy_modules() -> set[str] | None:
    """Names that only the heavy image has, or None if it was not built."""
    if not config.HEAVY_MODULES.exists():
        return None
    return set(config.HEAVY_MODULES.read_text(encoding="utf-8").split())


def choose_image(modules: set[str]) -> config.Image | None:
    """The image for a program that imports these modules; None if it needs the heavy one, not built."""
    heavy = heavy_modules()
    if heavy is not None:
        return config.HEAVY if modules & (heavy | WINDOW_MODULES) else config.LIGHT
    return None if modules & WINDOW_MODULES or modules - sys.stdlib_module_names else config.LIGHT
