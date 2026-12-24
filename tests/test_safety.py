"""The check of the text of a program, and the choice of its image. No containers here."""

import pytest

from pypam import config, safety

BLOCKED = [
    "import os\nos.system('id')", "import os\nos.popen('id')", "from os import system\nsystem('id')",
    "import os\ngetattr(os, 'system')('id')", "import subprocess", "from subprocess import run", "import ctypes",
    "import importlib", "import multiprocessing", "import _posixsubprocess", "__import__('os')", "eval('1')", "exec('1')",
    "().__class__.__base__.__subclasses__()", "import os\nf = os.system",
]


@pytest.mark.parametrize("code", BLOCKED)
def test_blocked(code):
    assert safety.check_code_safety(code).startswith("[Código Bloqueado]")


@pytest.mark.parametrize("code", ["print(1)", "import re\nre.compile('a')", "class A:\n    x = 1\ngetattr(A, 'x')", "sintaxe errada ("])
def test_accepted(code):
    assert safety.check_code_safety(code) is None


def image(code, files={}):
    return safety.choose_image(safety.follow_imports(code, files)[1])


def test_the_light_image_is_the_usual_one():
    assert image("import math, random, os.path\nfrom datetime import date") is config.LIGHT
    assert image("import does_not_exist") is config.LIGHT       # Python explains the error
    assert image("x = 'import numpy'") is config.LIGHT


@pytest.mark.parametrize("code", ["import numpy as np", "import matplotlib.pyplot as plt", "from sklearn import svm", "import turtle",
                                  "from PIL import Image", "def f():\n    import sympy"])
def test_packages_need_the_heavy_image(code):
    assert image(code) is config.HEAVY


def test_modules_of_the_student():
    files = {"a.py": b"import b", "b.py": b"import a, pandas", "numpy.py": b"", "unused.py": b"import scipy"}
    own, others = safety.follow_imports("import a", files)
    assert set(own) == {"a.py", "b.py"} and others == {"pandas"}
    assert image("import a", files) is config.HEAVY
    assert image("import numpy", files) is config.LIGHT         # a file of the student


def test_without_the_heavy_image(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "HEAVY_MODULES", tmp_path / "missing")
    assert image("import math") is config.LIGHT
    assert image("import turtle") is None and image("import numpy") is None
