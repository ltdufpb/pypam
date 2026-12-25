"""Shows the windows of matplotlib, Pillow, turtle and tkinter while the program runs.

The visualizer's program_pictures captures them. Here, each picture is sent at once, drawings
keep the speed of their animation, and long ones are seen at intervals.
"""

import ast
import hashlib
import os
import shutil
import sys
import time

sys.path.append("/recorder")

import program_pictures


class LivePictures(program_pictures.Pictures):
    def __init__(self, folder, modules, talk, interval, most):
        self.talk, self.interval, self.most = talk, interval, most
        self.sent, self.last, self.shot = 0, None, 0
        super().__init__(folder, ast.parse("".join(f"import {name}\n" for name in modules)))

    def send(self, data, final=False):
        key = hashlib.sha256(data).digest()
        if key == self.last or len(data) > program_pictures.MOST or (self.sent >= self.most - 1 and not final):
            return
        self.last = key
        self.sent += 1
        self.talk.send("picture", data)

    def open_window(self, images):
        for data in images:
            self.send(data)

    def due(self):
        """Whether it is time for another picture of a drawing that is changing."""
        now = time.monotonic()
        if now - self.shot < self.interval:
            return False
        self.shot = now
        return True

    # turtle and tkinter

    def prepare_windows(self, drawing):
        if drawing:
            import turtle
            delay = turtle.TurtleScreenBase._delay
        super().prepare_windows(drawing)
        if drawing:
            # With the pauses of the animation, which the visualizer removes.
            turtle.TurtleScreenBase._delay = delay
            turtle.TurtleScreenBase.mainloop = lambda screen: self.run_events(screen.cv.winfo_toplevel())
            update = turtle.TurtleScreenBase._update

            def updated(screen):
                update(screen)
                if self.due():
                    self.shoot()

            turtle.TurtleScreenBase._update = updated

    def shoot(self, final=False):
        if self.turtle is not None and self.turtle.Turtle._screen is not None:
            import tkinter
            try:
                self.send(self.grab(self.turtle.Turtle._screen.getcanvas()), final)
            except (tkinter.TclError, OSError):
                pass    # the program closed the window

    def run_events(self, root):
        """Nobody can click or close the window, so the loop ends when no timer is left."""
        import tkinter
        try:
            while True:
                root.update()
                if self.due():
                    self.send(self.grab(root))
                if not root.tk.call("after", "info"):
                    return
                time.sleep(0.01)
        except tkinter.TclError:
            pass

    def main_loop(self, root):
        self.run_events(root)
        try:
            super().main_loop(root)
        except Exception:
            pass        # the program closed the window

    # Moments when the picture must be up to date

    def before_input(self):
        self.shoot()
        self.show_figures()

    def finish(self):
        self.show_figures(final=True)
        self.shoot(final=True)

    def show_figures(self, final=False):
        window = sys.modules.get("live_window")
        if window:
            for data in window.waiting():
                self.send(data, final)


def prepare(folder, modules, talk, interval, most):
    if "matplotlib" in modules or os.environ.get("MPLBACKEND"):
        # matplotlib writes in this folder; the image has the list of fonts ready.
        shutil.copytree("/opt/matplotlib", os.environ["MPLCONFIGDIR"], dirs_exist_ok=True)
    return LivePictures(folder, modules, talk, interval, most)
