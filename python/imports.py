"""What a program imports and which keys it uses, found in its code before it runs."""

import ast
import os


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
    """Names of the pygame keys in the program, for the buttons shown on phones.

    A letter that does the same as an arrow, as in `keys[K_LEFT] or keys[K_a]` or `event.key in (K_LEFT, K_a)`, is left out,
    if all of them do."""
    found, repeated = set(), set()
    for source in follow(path)[0].values():
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        found |= key_names(tree)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Tuple, ast.List, ast.Set)) or isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
                together = key_names(node)
                if len(together & set(LETTERS.values())) != 1:      # a list of all the keys, for example
                    continue
                repeated |= {letter for letter, arrow in LETTERS.items() if {letter, arrow} <= together}
    # When only some of them repeat, as in a game that walks with W and S and turns with the arrows, all are shown.
    return sorted(found - repeated if repeated == found & set(LETTERS) else found)


LETTERS = {"w": "UP", "a": "LEFT", "s": "DOWN", "d": "RIGHT"}


def key_names(tree):
    names = (getattr(node, "attr", None) or getattr(node, "id", None) for node in ast.walk(tree))
    return {name[2:] for name in names if isinstance(name, str) and name.startswith("K_")}
