"""A window to choose a color."""

import tkinter as tk

from . import _base
from ._dialog import ask, buttons


def askcolor(color=None, **options):
    start = color or options.get("initialcolor") or "#808080"
    if isinstance(start, tuple):
        start = "#{:02x}{:02x}{:02x}".format(*map(int, start))
    start = _base.color(start)

    def build(window, close):
        values = [tk.IntVar(window, int(start[i:i + 2], 16)) for i in (1, 3, 5)]
        sample = tk.Label(window, bg=start, width=30, height=3, relief="sunken")
        chosen = lambda: "#{:02x}{:02x}{:02x}".format(*(value.get() for value in values))
        palette = tk.Frame(window)
        palette.pack(padx=12, pady=(12, 4))
        for number, name in enumerate(("black", "gray50", "white", "red", "orange", "yellow", "green", "cyan", "blue", "purple", "magenta", "brown")):
            def pick(name=name):
                for value, i in zip(values, (1, 3, 5)):
                    value.set(int(_base.color(name)[i:i + 2], 16))
                sample.config(bg=chosen())
            tk.Button(palette, bg=name, activebackground=name, width=2, padx=4, command=pick).grid(row=number // 6, column=number % 6, padx=2, pady=2)
        for value, name in zip(values, ("Vermelho", "Verde", "Azul")):
            row = tk.Frame(window)
            row.pack(fill="x", padx=12)
            tk.Label(row, text=name, width=9, anchor="w").pack(side="left")
            tk.Scale(row, from_=0, to=255, orient="horizontal", variable=value, length=220, command=lambda _: sample.config(bg=chosen())).pack(side="left", fill="x", expand=True)
        sample.pack(padx=12, pady=8, fill="x")
        buttons(window, [("OK", lambda: close(chosen())), ("Cancelar", close)], close)

    answer = ask(options.get("title") or "Escolher cor", build, options.get("parent"))
    return (tuple(int(answer[i:i + 2], 16) for i in (1, 3, 5)), answer) if answer else (None, None)


class Chooser:
    def __init__(self, master=None, **options):
        self.options = options

    def show(self, **options):
        return askcolor(**{**self.options, **options})
