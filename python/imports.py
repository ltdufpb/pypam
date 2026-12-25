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
        found |= key_names(tree) | key_ranges(tree)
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


def key_ranges(tree):
    """The keys between two others, as in `K_1 <= event.key <= K_4`."""
    found = set()
    for low, _, high in ranges(tree):
        ends = [next(iter(key_names(one)), "") for one in (low, high) if isinstance(one, (ast.Attribute, ast.Name))]
        if len(ends) == 2:
            found |= between(*ends)
    return found


def ranges(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and len(node.ops) == 2:
            if all(isinstance(one, (ast.Lt, ast.LtE)) for one in node.ops):
                yield node.left, *node.comparators


def between(low, high):
    if len(low) == len(high) == 1 and (low + high).isascii() and (low + high).isdigit() | ((low + high).isalpha() and low.islower() == high.islower()):
        return {chr(code) for code in range(ord(low), ord(high) + 1)}
    return set()


# ---------------------------------------------------------------------- Keys of matplotlib and tkinter

# Their names in the events of matplotlib and tkinter, and the ones of the buttons.
KEYS = {**{name: name.upper() for name in ("up", "down", "left", "right", "space", "return", "escape", "tab", "backspace", "delete", "pageup", "pagedown", "home",
                                           "end", "plus", "minus", *(f"f{number}" for number in range(1, 13)))},
        " ": "SPACE", "enter": "RETURN", "\r": "RETURN", "\n": "RETURN", "\x1b": "ESCAPE", "\t": "TAB", "\x08": "BACKSPACE", "\x7f": "DELETE", "prior": "PAGEUP",
        "next": "PAGEDOWN", "shift": "LSHIFT", "shift_l": "LSHIFT", "shift_r": "LSHIFT", "control": "LCTRL", "control_l": "LCTRL", "control_r": "LCTRL",
        "+": "PLUS", "-": "MINUS", "=": "EQUALS", "equal": "EQUALS", ",": "COMMA", "comma": "COMMA", ".": "PERIOD", "period": "PERIOD"}


def key_name(text):
    """The name of the button for a key, or None."""
    if len(text) == 1 and text.isascii() and text.isalnum():
        return text
    return KEYS.get(text.lower())


def compared_keys(path):
    """Names of the keys that functions of matplotlib and tkinter look for in their events, as in `event.key == "left"`.

    A text such as "left" or "r" is also an alignment or a color, so only the ones that meet the key of an event count."""
    trees = []
    for source in follow(path)[0].values():
        if b".key" in source or b".char" in source:
            try:
                trees.append(ast.parse(source))
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                continue
    return sorted({name for name in map(key_name, _Compared(trees).texts()) if name}) if trees else []


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


class _Compared:
    """Follows the key of the events through variables, attributes and calls, and finds the texts that it is compared with."""

    def __init__(self, trees):
        self.trees, self.functions, self.values = trees, {}, {}
        self.known = set()          # (function, variable), with None for global ones, and ("", attribute)
        self.scopes = []            # (function, its nodes, its variables)
        for tree in trees:
            self.scope(tree, None)

    def scope(self, function, outer):
        nodes, inner, queue = [], [], list(ast.iter_child_nodes(function))
        while queue:
            node = queue.pop()
            nodes.append(node)
            if isinstance(node, FUNCTIONS):
                inner.append(node)
            else:
                queue += ast.iter_child_nodes(node)
        shared = {name for node in nodes if isinstance(node, (ast.Global, ast.Nonlocal)) for name in node.names}
        own = {node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)} - shared
        if outer is not None:
            own |= {one.arg for one in ast.walk(function.args) if isinstance(one, ast.arg)}
            if not isinstance(function, ast.Lambda):
                self.functions.setdefault(function.name, []).append(function)
        places = {**(outer or {}), **{name: function if outer is not None else None for name in own}}
        self.scopes.append((nodes, places))
        for node in nodes:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    self.values.setdefault(self.place(target, places), []).append(node.value)
                    if isinstance(target, ast.Name) and isinstance(node.value, ast.Lambda):
                        self.functions.setdefault(target.id, []).append(node.value)
        for one in inner:
            self.scope(one, places)

    @staticmethod
    def place(node, places):
        if isinstance(node, ast.Name):
            return places.get(node.id), node.id
        return ("", node.attr) if isinstance(node, ast.Attribute) else None

    def is_key(self, node, places):
        if isinstance(node, ast.Attribute):
            return node.attr in ("key", "keysym", "char") or ("", node.attr) in self.known
        if isinstance(node, ast.Name):
            return self.place(node, places) in self.known
        if isinstance(node, ast.BoolOp):
            return any(self.is_key(one, places) for one in node.values)
        if isinstance(node, ast.IfExp):
            return self.is_key(node.body, places) or self.is_key(node.orelse, places)
        if isinstance(node, ast.NamedExpr):
            return self.is_key(node.value, places)
        if isinstance(node, ast.Call):      # event.key.lower(), str(event.key)
            if isinstance(node.func, ast.Attribute):
                return node.func.attr in ("lower", "upper", "strip", "casefold") and self.is_key(node.func.value, places)
            return isinstance(node.func, ast.Name) and node.func.id == "str" and any(self.is_key(one, places) for one in node.args)
        return False

    def follow(self, node, places):
        """Marks the places that receive the key."""
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Subscript):       # held[event.key] = True
                    if self.is_key(target.slice, places):
                        self.known.add(self.place(target.value, places))
                elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple) and len(target.elts) == len(node.value.elts):
                    self.known |= {self.place(one, places) for one, value in zip(target.elts, node.value.elts) if self.is_key(value, places)}
                elif node.value is not None and self.is_key(node.value, places):
                    self.known.add(self.place(target, places))
        elif isinstance(node, ast.Call):
            passed = [number for number, one in enumerate(node.args) if self.is_key(one, places)]
            named = [one.arg for one in node.keywords if one.arg and self.is_key(one.value, places)]
            if not passed and not named:
                return
            method = isinstance(node.func, ast.Attribute)
            name = node.func.attr if method else getattr(node.func, "id", None)
            if method and name in ("add", "append"):
                self.known.add(self.place(node.func.value, places))
            for function in self.functions.get(name, ()):
                names = [one.arg for one in (*function.args.posonlyargs, *function.args.args)]
                if method and names[:1] in (["self"], ["cls"]):
                    del names[0]
                self.known |= {(function, names[number]) for number in passed if number < len(names)} | {(function, one) for one in named}

    def texts(self):
        before = -1
        while before != len(self.known):
            before = len(self.known)
            for nodes, places in self.scopes:
                for node in nodes:
                    self.follow(node, places)
            self.known.discard(None)
        found = set()
        for nodes, places in self.scopes:
            for node in nodes:
                found.update(self.compared(node, places))
        return found

    def compared(self, node, places):
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            for left, operator, right in zip(sides, node.ops, sides[1:]):
                inside = isinstance(operator, (ast.In, ast.NotIn))
                if not inside and not isinstance(operator, (ast.Eq, ast.NotEq)):
                    continue
                if self.is_key(left, places):
                    yield from self.constants(right, places, inside)
                if self.is_key(right, places):
                    yield from self.constants(left, places, False)
            if len(sides) == 3 and self.is_key(sides[1], places) and next(ranges(node), None):
                if all(isinstance(one, ast.Constant) and isinstance(one.value, str) for one in (sides[0], sides[2])):
                    yield from between(sides[0].value, sides[2].value)
        elif isinstance(node, ast.Match) and self.is_key(node.subject, places):
            for case in node.cases:
                yield from (one.value for one in ast.walk(case.pattern) if isinstance(one, ast.Constant) and isinstance(one.value, str))
        elif isinstance(node, ast.Subscript):
            if self.is_key(node.slice, places):             # MOVES[event.key]
                yield from self.constants(node.value, places, True)
            elif self.is_key(node.value, places):           # held["left"]
                yield from self.constants(node.slice, places, False)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            base, name = node.func.value, node.func.attr
            if name == "isdigit" and self.is_key(base, places):
                yield from "0123456789"
            elif name in ("get", "pop", "index", "find") and node.args:
                if self.is_key(node.args[0], places):
                    yield from self.constants(base, places, True)
                elif name == "get" and self.is_key(base, places):
                    yield from self.constants(node.args[0], places, False)

    def constants(self, node, places, inside, depth=0):
        """The texts of a value. inside: whether the key is looked for in it, so that "wasd" is four keys."""
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                yield from node.value if inside else [node.value]
        elif isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            for one in node.elts:
                yield from self.constants(one, places, False, depth)
        elif isinstance(node, ast.Dict):
            for one in node.keys:
                if one is not None:
                    yield from self.constants(one, places, False, depth)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.BitOr)):
            for one in (node.left, node.right):
                yield from self.constants(one, places, inside, depth)
        elif isinstance(node, ast.Call) and node.args and getattr(node.func, "id", None) in ("list", "tuple", "set", "frozenset", "sorted"):
            yield from self.constants(node.args[0], places, True, depth)
        elif isinstance(node, (ast.Name, ast.Attribute)) and depth < 5:
            for value in self.values.get(self.place(node, places), ()):
                yield from self.constants(value, places, inside, depth + 1)
