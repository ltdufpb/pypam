"""Runs inside the heavy image after it is built: every package must import and every solver must work.

Prints the names that programs can import, one per line; PyPAM uses them to choose the image.
"""

import importlib
import sys
from importlib.metadata import packages_distributions

SOLVERS = ("COIN_CMD", "GLPK_CMD", "HiGHS", "SCIP_PY")


def best_with_pulp(name):
    """Maximize 3x + 2y, with x + y <= 4, x + 3y <= 6, x <= 3 and x, y >= 0. The best is 11."""
    import pulp
    problem = pulp.LpProblem("check", pulp.LpMaximize)
    x, y = problem.add_variable("x", 0, 3), problem.add_variable("y", 0)
    problem += 3 * x + 2 * y
    problem += x + y <= 4
    problem += x + 3 * y <= 6
    problem.solve(pulp.getSolver(name, msg=False))
    return pulp.value(problem.objective)


def best_with_ortools():
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x, y = model.new_int_var(0, 3, "x"), model.new_int_var(0, 4, "y")
    model.add(x + y <= 4)
    model.add(x + 3 * y <= 6)
    model.maximize(3 * x + 2 * y)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.solve(model)
    return solver.objective_value


def colours_drawn_by_turtle():
    """The virtual screen, tk and Pillow, together."""
    import os
    import subprocess
    reading, writing = os.pipe()
    subprocess.Popen(["Xvfb", "-displayfd", str(writing), "-screen", "0", "960x640x24", "-nolisten", "tcp"], pass_fds=[writing])
    os.close(writing)
    with os.fdopen(reading) as answer:
        os.environ["DISPLAY"] = ":" + answer.readline().strip()
    import turtle
    from PIL import ImageGrab
    turtle.forward(100)
    return len(ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).getcolors(10_000))


wanted = {line.split("==")[0].strip().lower() for line in open("/check/requirements.txt")
          if line.strip() and not line.startswith("#")}
names = {}
for module, packages in packages_distributions().items():
    if not module.startswith("_") and module.isidentifier():
        names[module] = {package.lower() for package in packages}

found = set()
for module, packages in names.items():
    if packages & wanted:
        importlib.import_module(module)
        found |= packages & wanted
if wanted - found:
    sys.exit(f"cannot be imported: {', '.join(sorted(wanted - found))}")

for name in SOLVERS:
    if abs(best_with_pulp(name) - 11) > 1e-6:
        sys.exit(f"wrong answer from {name}")
if abs(best_with_ortools() - 11) > 1e-6:
    sys.exit("wrong answer from ortools")

if colours_drawn_by_turtle() < 2:
    sys.exit("turtle does not draw")

print("\n".join(sorted({*names, "turtle", "tkinter"} - {"pip", "setuptools", "wheel"})))
