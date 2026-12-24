"""The matplotlib backend of a running program: like the visualizer's, plus plt.pause().

Chosen with MPLBACKEND=module://live_window.
"""

import io

import program_pictures
from matplotlib._pylab_helpers import Gcf
from program_pictures import matplotlib_window

pending = set()     # figures that changed after their last picture


def picture(figure):
    data = io.BytesIO()
    figure.savefig(data, format="png", dpi=figure.dpi * 1.5)
    return data.getvalue()


def waiting():
    """Pictures of the figures of an animation that were not shown yet."""
    images = [picture(manager.canvas.figure) for manager in Gcf.get_all_fig_managers() if manager.num in pending]
    pending.clear()
    return images


class Window(matplotlib_window.Window):
    @classmethod
    def pyplot_show(cls, *, block=None):
        if block is not False:      # show() waits for the windows, which close at once
            pending.clear()
            return super().pyplot_show(block=block)
        # show(block=False) and pause(): the figures stay open and may change.
        pending.update(manager.num for manager in Gcf.get_all_fig_managers())
        if program_pictures.current.due():
            program_pictures.current.open_window(waiting())


class FigureCanvas(matplotlib_window.FigureCanvas):
    manager_class = Window


FigureManager = Window
