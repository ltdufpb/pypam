"""The recording of a program that has just run."""

import base64

import pytest

from pypam import config


@pytest.fixture
def replay(student):
    def replay(code, run=None, files=(), inputs=()):
        response = student.post("/replay", json={"name": "programa.py", "code": code, "files": list(files),
                                                 "inputs": run.inputs if run else list(inputs), "seed": run.seed if run else 1})
        assert response.status_code == 200, response.text
        return response.json()

    return replay


def test_a_replay_repeats_the_execution(run, replay):
    code = ("import random\nimport util\nn = int(input('N: '))\nprint(util.dobro(n), random.randint(1, 10**9), {'a', 'b', 'c', 'd'})\n"
            "print(open('dados.txt').read())")
    files = [{"name": name, "d": base64.b64encode(data).decode()}
             for name, data in (("dados.txt", b"abc"), ("util.py", b"def dobro(n):\n    return 2 * n"))]
    first = run(code, ["21", "\x7f\x7f", "30\n"], files=files, after="N:")
    recording = replay(code, first, files)
    assert first.code == 0 and first.inputs == ["30"]
    # The terminal also shows the correction of what was typed, on the first line.
    assert recording["output"].split("\n")[1:] == first.output.split("\n")[1:]
    assert len(recording["steps"]) >= 5 and "limit" not in recording


def test_long_programs_stop_at_the_limit(replay):
    recording = replay("n = 0\nwhile True:\n    n += 1")
    assert len(recording["steps"]) == config.REPLAY_STEPS and recording["limit"]


def test_recursion_fits_in_the_memory(replay):
    assert len(replay("def f(n):\n    return n if n < 2 else f(n - 1) + f(n - 2)\nprint(f(25))")["steps"]) == config.REPLAY_STEPS


def test_errors_are_recorded(replay):
    assert replay("a = 1\nb = a / 0")["failure"] == "ZeroDivisionError"


def test_a_square_is_drawn_step_by_step(replay):
    recording = replay("import turtle\nt = turtle.Turtle()\nfor _ in range(4):\n    t.forward(100)\n    t.left(90)")
    assert len(recording["pictures"]) >= 8
    assert "pictures" in recording["steps"][-1]


@pytest.mark.timeout(100)
def test_long_drawings_finish(replay):
    recording = replay("import turtle\nt = turtle.Turtle()\nfor n in range(5000):\n    t.forward(n % 200)\n    t.left(91)")
    assert len(recording["steps"]) == config.REPLAY_STEPS
    assert config.REPLAY_PICTURES <= len(recording["pictures"]) < 700


def test_graphs_and_arrays(replay):
    recording = replay("import numpy as np\nimport matplotlib.pyplot as plt\na = np.array([1, 2, 3])\nplt.plot(a)\nplt.show()")
    assert len(recording["pictures"]) == 1
    assert any(item.get("text") == "array([1, 2, 3])" for item in recording["objects"])


@pytest.mark.parametrize("change", [{"seed": "1"}, {"seed": -1}, {"inputs": [1]}, {"inputs": "a"}, {"name": "../a.py"}, {"name": "a.txt"},
                                    {"code": 3}, {"files": [{"name": "a"}]}, {"files": "x"}, {"code": "import subprocess"}])
def test_invalid_requests(student, change):
    assert student.post("/replay", json={"code": "print(1)", "seed": 1, "inputs": [], **change}).status_code == 400


def test_slow_programs_are_refused(student, monkeypatch):
    monkeypatch.setattr(config, "REPLAY_TIMEOUT", 3)
    response = student.post("/replay", json={"code": "import time\ntime.sleep(60)", "seed": 1})
    assert response.status_code == 400 and "demorou" in response.json()["msg"]


def test_requests_have_a_limit(student):
    response = student.post("/replay", content=b" " * (config.MAX_REQUEST_BYTES + 1))
    assert response.status_code == 413
