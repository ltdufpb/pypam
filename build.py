#!/usr/bin/env python3
"""Creates site/, the folder that is published: a static site, with everything that PyPAM 2 needs.

Pyodide and the packages are downloaded once to cache/, and their SHA-256 is always checked.
To add a package that Pyodide has, write its name in PACKAGES and run `make site`.
"""

import gzip
import hashlib
import json
import re
import shutil
import sys
import tarfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PACKAGES = ["numpy", "scipy", "pandas", "scikit-learn", "scikit-image", "statsmodels", "sympy", "matplotlib", "pillow", "pygame-ce"]

PYODIDE = "314.0.8"
CORE = f"https://github.com/pyodide/pyodide/releases/download/{PYODIDE}/pyodide-core-{PYODIDE}.tar.bz2"
CORE_SHA256 = "ff3e5f9d9bc8e98ff30b99515535fc24d375994f47a978c61975d653e162ca37"
CORE_FILES = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip"]
PACKAGE_ADDRESS = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE}/full/"
# turtle is Python's own, over the tkinter of python/tkinter. Pyodide leaves it out because it has no tkinter.
TURTLE = "https://raw.githubusercontent.com/python/cpython/v3.14.2/Lib/turtle.py"
TURTLE_SHA256 = "6074e63c2aab6998418e55b0ebc74c8a64c2813a8c079e12a0fbee8ddf2c13c5"
VISUALIZER = "https://github.com/ltdufpb/python-program-visualizer"

HERE = Path(__file__).resolve().parent
CACHE, SITE = HERE / "cache", HERE / "site"
COMPRESSED = {".js", ".mjs", ".css", ".html", ".json", ".wasm", ".svg", ".webmanifest"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(address, name, expected):
    path = CACHE / name
    if not path.exists() or sha256(path) != expected:
        print("downloading", name, flush=True)
        request = urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0"})
        partial = path.with_name(name + ".partial")
        with urllib.request.urlopen(request, timeout=300) as response, open(partial, "wb") as file:
            shutil.copyfileobj(response, file)
        if sha256(partial) != expected:
            partial.unlink()
            sys.exit(f"{name}: unexpected SHA-256; nothing was changed")
        partial.rename(path)
    return path


def with_dependencies(names, packages):
    by_name = {normal(name): package for name, package in packages.items()}
    found, queue = {}, list(names)
    while queue:
        name = normal(queue.pop())
        if name not in found:
            found[name] = by_name[name]
            queue += by_name[name]["depends"]
    return found


def normal(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def visualizer_folder():
    for folder in (HERE.parent / "python-program-visualizer", CACHE / "python-program-visualizer"):
        if (folder / "python_program_visualizer").is_dir():
            return folder / "python_program_visualizer"
    sys.exit(f"Clone {VISUALIZER} beside this folder.")


def build():
    CACHE.mkdir(exist_ok=True)
    core = download(CORE, f"pyodide-core-{PYODIDE}.tar.bz2", CORE_SHA256)
    new = HERE / "site.new"
    shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(HERE / "web", new, ignore=shutil.ignore_patterns("codemirror-entry.js"))
    pyodide = new / "pyodide"
    pyodide.mkdir()
    with tarfile.open(core) as archive:
        for name in CORE_FILES:
            (pyodide / name).write_bytes(archive.extractfile(f"pyodide/{name}").read())
        lock = json.loads(archive.extractfile("pyodide/pyodide-lock.json").read())

    chosen = with_dependencies(PACKAGES, lock["packages"])
    with ThreadPoolExecutor(6) as pool:
        paths = pool.map(lambda item: download(PACKAGE_ADDRESS + item["file_name"], item["file_name"], item["sha256"]), chosen.values())
        for path in paths:
            shutil.copy(path, pyodide / path.name)
    for item in chosen.values():
        item["size"] = (pyodide / item["file_name"]).stat().st_size
    lock["packages"] = chosen
    (pyodide / "pyodide-lock.json").write_text(json.dumps(lock))

    # Python's own part, in one file.
    visualizer = visualizer_folder()
    sources = {str(path.relative_to(HERE / "python")): path.read_text() for path in sorted((HERE / "python").rglob("*.py"))}
    sources["turtle.py"] = download(TURTLE, "turtle.py", TURTLE_SHA256).read_text()
    for path in sorted((visualizer / "recorder").rglob("*")):
        if path.is_file() and path.suffix in (".py", ".json") and "__pycache__" not in path.parts:
            sources[f"recorder/{path.relative_to(visualizer / 'recorder')}"] = path.read_text()
    (new / "python.json").write_text(json.dumps(sources, ensure_ascii=False))
    (new / "visualizer").mkdir()
    for path in (visualizer / "web").iterdir():
        if path.name.startswith("visualizer"):
            shutil.copy(path, new / "visualizer")

    # The list of files, which the service worker uses to keep them on the device and to update only what changed.
    files = {path.relative_to(new).as_posix(): path for path in sorted(new.rglob("*")) if path.is_file()}
    packages = {f"pyodide/{item['file_name']}" for item in chosen.values()}
    listed = {name: sha256(path)[:16] for name, path in files.items() if name != "sw.js"}
    version = hashlib.sha256(json.dumps(listed).encode()).hexdigest()[:12]
    worker = new / "sw.js"
    if worker.exists():
        worker.write_text(worker.read_text().replace("/*FILES*/{}", json.dumps({name: value for name, value in listed.items() if name not in packages}))
                          .replace("/*PACKAGES*/{}", json.dumps({name: listed[name] for name in sorted(packages)})).replace("VERSION", version))
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(compress, [path for path in new.rglob("*") if path.suffix in COMPRESSED]))

    old = HERE / "site.old"
    shutil.rmtree(old, ignore_errors=True)
    if SITE.exists():
        SITE.rename(old)
    new.rename(SITE)
    shutil.rmtree(old, ignore_errors=True)
    first = sum((new_size(SITE / name)) for name in files if name not in packages)
    print(f"site/ version {version}: {first / 1e6:.1f} MB in the first visit, {sum(item['size'] for item in chosen.values()) / 1e6:.1f} MB of packages")


def compress(path):
    path.with_name(path.name + ".gz").write_bytes(gzip.compress(path.read_bytes(), 9, mtime=0))


def new_size(path):
    compressed = path.with_name(path.name + ".gz")
    return (compressed if compressed.exists() else path).stat().st_size


if __name__ == "__main__":
    build()
