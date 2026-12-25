import base64
import json
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="session")
def run():
    """Runs a program with the Python of the browser, in Node."""
    def runner(code, steps=(), *, name="programa.py", files=None, **request):
        encoded = {path: base64.b64encode(data.encode() if isinstance(data, str) else data).decode() for path, data in (files or {}).items()}
        done = subprocess.run(["node", HERE / "node_worker.mjs"], text=True, capture_output=True, timeout=110,
                              input=json.dumps({"name": name, "code": code, "steps": list(steps), "files": encoded, **request}))
        assert done.stdout.strip(), done.stderr[-3000:]
        answer = json.loads(done.stdout.strip().splitlines()[-1])
        answer["files"] = {path: base64.b64decode(data) for path, data in answer["files"].items()}
        for picture in answer["pictures"]:
            picture["data"] = base64.b64decode(picture["data"])
        answer["inputs"] = [message["line"] for message in answer["messages"] if message["type"] == "input"]
        return answer
    return runner
