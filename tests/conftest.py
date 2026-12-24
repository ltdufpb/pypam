import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Before importing pypam: the tests never touch the real credential files.
os.environ["PYPAM_DATA"] = tempfile.mkdtemp(prefix="pypam_tests_")
atexit.register(shutil.rmtree, os.environ["PYPAM_DATA"], ignore_errors=True)

from fastapi.testclient import TestClient

from pypam import auth, config, execution
from pypam.app import app


@pytest.fixture(autouse=True)
def credentials():
    auth.save_students({"testuser": auth.get_password_hash("testpass")})
    config.ADMIN_FILE.write_text(f"admin:{auth.get_password_hash('admin123')}\n", encoding="utf-8")
    auth.failed_logins.clear()
    execution.active_users.clear()


@pytest.fixture(scope="session")
def server():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def student(server):
    server.cookies.clear()
    assert server.post("/login", json={"username": "testuser", "password": "testpass"}).json()["success"]
    return server


class Run:
    """Everything that a program sent to the browser."""

    def __init__(self, messages):
        self.output = "".join(m["d"] for m in messages if m["t"] == "out").replace("\r\n", "\n")
        self.code = next(m["c"] for m in messages if m["t"] == "end")
        self.inputs = [m["d"] for m in messages if m["t"] == "input"]
        self.pictures = [m["d"] for m in messages if m["t"] == "pic"]
        self.files = {m["name"]: m["d"] for m in messages if m["t"] == "file"}
        self.seed = next((m["seed"] for m in messages if m["t"] == "start"), None)


@pytest.fixture
def run(student):
    def run(code, typed=(), name="programa.py", files=(), after=None):
        """Types at once or, with `after`, when this text appears on the terminal."""
        with student.websocket_connect("/ws") as ws:
            ws.send_json({"name": name, "code": code, "files": list(files)})
            messages = []
            while not messages or messages[-1]["t"] != "end":
                if typed and (not after or after in "".join(m["d"] for m in messages if m["t"] == "out")):
                    for data in typed:
                        ws.send_json({"t": "in", "d": data})
                    typed = ()
                messages.append(ws.receive_json())
        return Run(messages)

    return run
