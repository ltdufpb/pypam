"""What a program imports and which keys it uses, found in its code before it runs."""

import ast
import os
import re


def read(path):
    try:
        with open(path, "rb") as file:
            return file.read()
    except OSError:
        return None


def imported_by(source):
    """Full names of the modules that a source file imports."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return set()
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = "." * node.level + (node.module or "")
            found.add(base)
            found |= {f"{base}.{alias.name}" if node.module else f"{base}{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name in ("import_module", "__import__"):
                found.add(node.args[0].value)
    return found


def follow(path):
    """The student's own files that a program uses, directly or not, and the first names of the other modules."""
    folder, own, others, queue = os.path.dirname(path), {}, set(), [path]
    while queue:
        current = queue.pop()
        if current in own:
            continue
        source = read(current)
        if source is None:
            continue
        own[current] = source
        for name in imported_by(source):
            level = len(name) - len(name.lstrip("."))
            base = os.path.dirname(current) if level else folder
            for _ in range(level - 1):
                base = os.path.dirname(base)
            parts = [part for part in name.split(".") if part]
            candidates = []
            for end in range(1, len(parts) + 1):
                place = os.path.join(base, *parts[:end])
                candidates += [place + ".py", os.path.join(place, "__init__.py")]
            mine = [item for item in candidates if os.path.isfile(item)]
            queue += mine
            if not mine and not level and parts:
                others.add(parts[0])
    return own, others


def used_by(path):
    return follow(path)[1]


def keys_used(path):
    """Names of the pygame keys in the program, for the buttons shown on phones."""
    text = b"\n".join(follow(path)[0].values()).decode("utf-8", errors="replace")
    return sorted(set(re.findall(r"\bK_(\w+)", text)))
