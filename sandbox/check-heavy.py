"""Runs inside the heavy image after it is built: every package must import and turtle must draw.

Prints the names that programs can import, one per line; PyPAM uses them to choose the image.
"""

import importlib
import sys
from importlib.metadata import packages_distributions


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

if colours_drawn_by_turtle() < 2:
    sys.exit("turtle does not draw")

print("\n".join(sorted({*names, "turtle", "tkinter"} - {"pip", "setuptools", "wheel"})))
