"""Records the student's program step by step, with the recorder of the visualizer."""

import importlib.util
import json
import os
import random
import shutil
import sys
import tempfile
import time

import _page

RECORDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recorder")
STEPS = 1500
PICTURES = 300      # drawings are seen after each step up to this number, and then at intervals


def record(request):
    """Runs the program again, with the same lines typed, files and random numbers, and sends the recording."""
    sys.path.insert(0, RECORDER)
    os.environ.update(DISPLAY="page", MPLBACKEND="module://program_pictures.matplotlib_window")
    spec = importlib.util.spec_from_file_location("trace_program", os.path.join(RECORDER, "trace-program.py"))
    recorder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recorder)
    import program_pictures

    class Pictures(program_pictures.Pictures):
        """Windows are drawn by the page, so their pictures are drawings (SVG)."""

        def keep(self, data, kind, name=""):
            return super().keep(data, "svg" if data.startswith(b"<svg") else kind, name)

        @staticmethod
        def grab(widget):
            import tkinter
            return tkinter._svg() or b"<svg xmlns='http://www.w3.org/2000/svg'/>"

    # The files that the program saves go to a copy.
    folder = os.path.join(tempfile.mkdtemp(), "app")
    shutil.copytree("/app", folder)
    path = os.path.join("/app", request["name"])
    os.chdir(os.path.dirname(os.path.join(folder, request["name"])))
    sleep = time.sleep
    time.sleep = lambda seconds: sleep(min(seconds, 0.02))      # the pauses are not in the recording
    random.seed(request["seed"])
    result = recorder.record(path, request["inputs"], STEPS, False, lambda nodes: Pictures(folder, nodes, PICTURES))
    _page.send_recording(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8", errors="replace"))
    return 0
