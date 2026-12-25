"""Records the student's program inside the container, with the recorder of the visualizer."""

import importlib.util
import json
import os
import shutil
import sys
import tempfile

import channel
import guard

FOLDER = "/app"
RECORDER = "/recorder/trace-program.py"


class Result:
    """Where the recorder prints the recording."""

    def __init__(self, talk):
        self.talk, self.parts = talk, []

    def write(self, text):
        self.parts.append(text)

    def flush(self):
        if self.parts:
            data = "".join(self.parts).encode("utf-8", errors="replace")
            self.parts.clear()
            self.talk.send("recording", data)


talk = channel.Channel()
request = talk.receive(FOLDER)
if request["pictures"]:
    shutil.copytree("/opt/matplotlib", os.environ["MPLCONFIGDIR"], dirs_exist_ok=True)
sys.path[0] = os.path.dirname(RECORDER)
spec = importlib.util.spec_from_file_location("trace_program", RECORDER)
recorder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recorder)
sys.argv = [RECORDER, os.path.join(FOLDER, request["name"]), "--files", FOLDER,
            "--inputs", json.dumps(request["inputs"]), "--max-steps", str(request["steps"]),
            "--every-picture", str(request["every"]), "--random-seed", str(request["seed"])]
sys.stdout = Result(talk)
guard.install(FOLDER, tempfile.gettempdir())
for name in ("channel", "guard"):
    del sys.modules[name]       # the student may have files with these names
recorder.main()
