"""The recording of a program that has just run, for the step-by-step view."""

import json

import pytest

STEPS = 1500


@pytest.fixture
def replay(run):
    def replay(code, inputs=(), files=None, seed=1, name="programa.py", seconds=60):
        result = run(code, name=name, files=files, seconds=seconds, more={"replay": True, "inputs": list(inputs), "seed": seed})
        recordings = [message["data"] for message in result["messages"] if message["type"] == "recording"]
        assert len(recordings) == 1, result["output"]
        assert not result["files"]      # what the program saves again does not replace the student's files
        return json.loads(bytes(recordings[0].values() if isinstance(recordings[0], dict) else recordings[0]))
    return replay


def test_a_replay_repeats_the_execution(run, replay):
    code = ("import random\nimport util\nn = int(input('N: '))\nprint(util.dobro(n), random.randint(1, 10**9), {'a', 'b', 'c', 'd'})\n"
            "print(open('dados.txt').read())\nopen('dados.txt', 'w').write('mudou')")
    files = {"jogo/dados.txt": "abc", "jogo/util.py": "def dobro(n):\n    return 2 * n"}
    first = run(code, [{"after": "N:", "type": "30\n"}], name="jogo/a.py", files=files)
    recording = replay(code, first["inputs"], files, name="jogo/a.py")
    assert first["code"] == 0 and first["inputs"] == ["30"]
    assert recording["output"] == first["output"]
    assert len(recording["steps"]) >= 5 and "limit" not in recording


def test_limits_errors_and_pauses(replay):
    recording = replay("n = 0\nwhile True:\n    n += 1")
    assert len(recording["steps"]) == STEPS and recording["limit"]
    assert len(replay("def f(n):\n    return n if n < 2 else f(n - 1) + f(n - 2)\nprint(f(25))")["steps"]) == STEPS
    assert replay("a = 1\nb = a / 0")["failure"] == "ZeroDivisionError"
    assert replay("import time\nfor i in range(3):\n    time.sleep(20)\nprint('fim')", seconds=20)["output"] == "fim\n"


def test_a_square_is_drawn_step_by_step(replay):
    recording = replay("import turtle\nt = turtle.Turtle()\nfor _ in range(4):\n    t.forward(100)\n    t.left(90)")
    assert len(recording["pictures"]) >= 8 and "pictures" in recording["steps"][-1]
    assert all(picture["data"].startswith("PHN2Zy") for picture in recording["pictures"])       # <svg


def test_long_drawings_finish(replay):
    recording = replay("import turtle\nt = turtle.Turtle()\nfor n in range(5000):\n    t.forward(n % 200)\n    t.left(91)", seconds=90)
    assert len(recording["steps"]) == STEPS and 300 <= len(recording["pictures"]) < 700


def test_windows_do_not_wait_for_the_student(replay):
    recording = replay("import tkinter as tk\nroot = tk.Tk()\nb = tk.Button(root, text='Oi', command=print)\nb.pack()\nroot.mainloop()\nprint('fim')", seconds=20)
    assert recording["output"] == "fim\n" and recording["pictures"]


def test_graphs_and_arrays(replay):
    recording = replay("import numpy as np\nimport matplotlib.pyplot as plt\na = np.array([1, 2, 3])\nplt.plot(a)\nplt.show()")
    assert len(recording["pictures"]) == 1
    assert any(item.get("text") == "array([1, 2, 3])" for item in recording["objects"])
