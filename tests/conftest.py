import base64
import json
import queue
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))      # serve.py


@pytest.fixture(scope="session")
def run():
    """Runs a program with the Python of the browser, in Node. Also accepts several at the same time, from threads."""
    free, all_of_them = queue.LifoQueue(), []

    def runner(code, steps=(), *, name="programa.py", files=None, **request):
        encoded = {path: base64.b64encode(data.encode() if isinstance(data, str) else data).decode() for path, data in (files or {}).items()}
        try:
            process = free.get_nowait()
        except queue.Empty:
            process = subprocess.Popen(["node", HERE / "node_worker.mjs"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            all_of_them.append(process)
        process.stdin.write(json.dumps({"name": name, "code": code, "steps": list(steps), "files": encoded, **request}) + "\n")
        process.stdin.flush()
        answer = json.loads(process.stdout.readline())
        free.put(process)
        answer["files"] = {path: base64.b64decode(data) for path, data in answer["files"].items()}
        for picture in answer["pictures"]:
            picture["data"] = base64.b64decode(picture["data"])
        answer["inputs"] = [message["line"] for message in answer["messages"] if message["type"] == "input"]
        return answer
    yield runner
    for process in all_of_them:
        process.stdin.close()
        process.wait(timeout=10)
