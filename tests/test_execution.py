"""Programs that run normally: terminal, files and pictures."""

import base64
import gc
import os
import sys
import tempfile
import time

import pytest

from pypam import config, execution


def file(name, text):
    return {"name": name, "d": base64.b64encode(text.encode()).decode()}


def text(run, name):
    return base64.b64decode(run.files[name]).decode()


def png_size(data):
    data = base64.b64decode(data)
    assert data.startswith(b"\x89PNG")
    return int.from_bytes(data[16:20]), int.from_bytes(data[20:24])


def test_output_and_accents(run):
    result = run("print('Olá ' * 3000)\nprint(2 + 2)")
    assert result.output == "Olá " * 3000 + "\n4\n" and result.code == 0


def test_backspace_erases_before_input_returns(run):
    # The browser sends one DEL per erased character, as when a mobile keyboard corrects a word.
    result = run("print(repr(input('? ')))\ninput()", ["ola mudno", "\x7f\x7f\x7f", "ndo.", "\n", "\n"])
    assert "'ola mundo.'" in result.output
    assert result.inputs == ["ola mundo.", ""]


def test_errors_show_only_the_code_of_the_student(run):
    result = run("def f():\n    return 1 / 0\ntry:\n    f()\nexcept ZeroDivisionError:\n    int('x')", name="conta.py")
    assert result.code == 1
    assert 'File "/app/conta.py", line 2, in f' in result.output and "During handling" in result.output
    assert "/sandbox" not in result.output and "frozen" not in result.output
    result = run("print('a'\nx = 1")
    assert "SyntaxError" in result.output and "Traceback" not in result.output


@pytest.mark.parametrize("code, expected", [("import sys\nsys.exit(3)", 3), ("raise SystemExit", 0), ("import os\nos._exit(4)", 4)])
def test_exit_codes(run, code, expected):
    assert run(code).code == expected


def test_nothing_is_left_behind(student, run, monkeypatch):
    with tempfile.TemporaryDirectory(prefix="pypam_tests_") as folder:
        monkeypatch.setattr(tempfile, "tempdir", folder)
        for _ in range(3):
            run("print(1)")
        with student.websocket_connect("/ws") as ws:        # the student leaves in the middle
            ws.send_json({"code": "input('?')"})
            while "?" not in ws.receive_json().get("d", ""):
                pass
        run("print(1)")         # waits for the end of the previous one
        label = [f"{name}={value}" for name, value in execution.LABEL.items()]
        for _ in range(50):     # the removal ends a little after the program
            left = os.listdir(folder), execution.podman().containers.list(all=True, filters={"label": label}, sparse=True)
            if left == ([], []):
                break
            time.sleep(0.1)
        assert left == ([], [])


def test_connections_are_closed_without_errors(student, run, monkeypatch):
    """Errors when Python closes something by itself do not stop anything, but fill the log."""
    errors = []
    monkeypatch.setattr(sys, "unraisablehook", lambda error: errors.append(repr(error.exc_value)))
    for _ in range(3):
        run("print(1)")
    with student.websocket_connect("/ws") as ws:            # the student leaves in the middle
        ws.send_json({"code": "input('?')"})
        while "?" not in ws.receive_json().get("d", ""):
            pass
    run("print(1)")
    gc.collect()
    assert errors == []


def test_control_c(run):
    result = run("input('?')", ["\x03"], after="?")
    assert "KeyboardInterrupt" in result.output and result.code == 130


def test_files_go_in_and_changed_ones_come_out(run):
    code = ("import util\nx = open('entrada.txt').read()\nprint(util.dobro(int(x)))\n"
            "open('saida.txt', 'w').write('fim')\nopen('entrada.txt', 'a').write('0')\nimport os\nos.mkdir('pasta')")
    result = run(code, files=[file("entrada.txt", "21"), file("util.py", "def dobro(n):\n    return 2 * n"), file("igual.txt", "x")])
    assert result.output == "42\n"
    assert set(result.files) == {"saida.txt", "entrada.txt"} and text(result, "entrada.txt") == "210"


def test_files_are_kept_after_an_error_and_a_timeout(run, monkeypatch):
    assert text(run("open('a.txt', 'w').write('1')\n1 / 0"), "a.txt") == "1"
    monkeypatch.setattr(config, "EXECUTION_TIMEOUT", 3)
    result = run("f = open('b.txt', 'w')\nf.write('2')\nf.close()\nwhile True:\n    pass")
    assert text(result, "b.txt") == "2" and "[Execution Timeout]" in result.output and result.code == 137


@pytest.mark.parametrize("name", ["../x", "a/b", ".escondido", "", "a\nb", "x" * 200, None])
def test_invalid_names_are_refused(run, name):
    result = run("print(1)", files=[{"name": name, "d": ""}])
    assert result.code == 1 and "inválido" in result.output


def test_too_many_bytes_are_refused(run):
    result = run("print(1)", files=[file("a.txt", "x" * (config.MAX_FILES_BYTES + 1))])
    assert "[Limite]" in result.output


def test_matplotlib(run):
    result = run("import matplotlib.pyplot as plt\nplt.plot([1, 2])\nplt.show()\nplt.bar([1, 2], [3, 4])\nplt.show()\n"
                 "plt.pie([1, 2])\nplt.savefig('pizza.png')")
    assert result.code == 0, result.output
    assert len(result.pictures) == 2 and set(result.files) == {"pizza.png"}
    assert png_size(result.pictures[0])[0] > 600


def test_matplotlib_animation(run):
    result = run("import matplotlib.pyplot as plt\nfor n in range(30):\n    plt.cla()\n    plt.bar([1], [n])\n    plt.pause(0.05)\n")
    assert result.code == 0, result.output
    assert 2 <= len(result.pictures) <= 30


def test_turtle(run):
    result = run("import turtle\nt = turtle.Turtle()\nfor _ in range(4):\n    t.forward(100)\n    t.left(90)\ninput()\nt.clear()\nturtle.done()", ["\n"])
    assert result.code == 0, result.output
    assert len(result.pictures) >= 3
    assert len(set(result.pictures)) >= 3 and png_size(result.pictures[0])[0] > 300


def test_turtle_with_timer(run):
    result = run("import turtle\nt = turtle.Turtle(visible=False)\nn = 0\ndef move():\n    global n\n    n += 1\n    t.forward(20)\n"
                 "    if n < 5:\n        turtle.ontimer(move, 250)\nmove()\nturtle.mainloop()\nprint(n)")
    assert result.output == "5\n" and len(result.pictures) >= 4


def test_pillow_and_tkinter(run):
    assert len(run("from PIL import Image\nImage.new('RGB', (30, 20), 'red').show()").pictures) == 1
    result = run("import tkinter as tk\nw = tk.Tk()\ntk.Label(w, text='Oi').pack()\nw.mainloop()\nprint('fim')")
    assert result.output == "fim\n" and result.pictures


@pytest.mark.parametrize("code", [
    "import numpy as np\nprint(np.linalg.solve(np.array([[2., 0], [0, 4]]), np.array([2., 4])))",
    "import pandas as pd\npd.DataFrame({'a': [1, 2]}).to_csv('t.csv')\nprint(pd.read_csv('t.csv').a.sum())",
    "from scipy import optimize, stats, integrate\nprint(optimize.brentq(lambda x: x * x - 2, 0, 2))",
    "from sklearn.ensemble import RandomForestClassifier as R\nfrom sklearn.datasets import load_iris\nx, y = load_iris(return_X_y=True)\nprint(R(20).fit(x, y).score(x, y))",
    "from skimage import data, filters\nprint(filters.sobel(data.camera()).shape)",
    "import statsmodels.api as sm\nprint(sm.OLS([1, 2, 3], sm.add_constant([1, 2, 3])).fit().params)",
    "import sympy as s\nx = s.symbols('x')\nprint(s.integrate(s.sin(x) * x, x))",
], ids=["numpy", "pandas", "scipy", "sklearn", "skimage", "statsmodels", "sympy"])
def test_packages(run, code):
    result = run(code + "\nprint('peak', int(open('/sys/fs/cgroup/memory.peak').read()) >> 20)")
    print(result.output)
    assert result.code == 0, result.output
