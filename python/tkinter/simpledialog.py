"""Windows that ask for a text or a number."""

import tkinter as tk
from tkinter import messagebox

from ._dialog import ask, buttons


def _ask(title, prompt, convert, problem, options):
    def build(window, close):
        tk.Label(window, text=prompt or "", justify="left", wraplength=360).pack(padx=16, pady=(14, 4), anchor="w")
        entry = tk.Entry(window, show=options.get("show") or "", width=30, highlightthickness=0)
        entry.pack(padx=16, pady=(0, 8), fill="x")
        if options.get("initialvalue") is not None:
            entry.insert(0, str(options["initialvalue"]))
            entry.select_range(0, "end")

        def accept(event=None):
            try:
                value = convert(entry.get())
            except ValueError:
                messagebox.showwarning("Valor inválido", problem, parent=window)
                return
            low, high = options.get("minvalue"), options.get("maxvalue")
            if low is not None and value < low:
                messagebox.showwarning("Valor muito pequeno", f"O menor valor aceito é {low}.", parent=window)
            elif high is not None and value > high:
                messagebox.showwarning("Valor muito grande", f"O maior valor aceito é {high}.", parent=window)
            else:
                close(value)
        entry.bind("<Return>", accept)
        buttons(window, [("OK", accept), ("Cancelar", close)], close)
        return entry
    return ask(title, build, options.get("parent"))


def askstring(title, prompt, **options):
    return _ask(title, prompt, str, "", options)


def askinteger(title, prompt, **options):
    return _ask(title, prompt, int, "Digite um número inteiro.", options)


def askfloat(title, prompt, **options):
    return _ask(title, prompt, float, "Digite um número.", options)


class Dialog(tk.Toplevel):
    """To be extended by the program, with body(), validate() and apply()."""

    def __init__(self, parent, title=None):
        super().__init__(parent)
        if title:
            self.title(title)
        self.parent, self.result = parent, None
        body = tk.Frame(self)
        self.initial_focus = self.body(body)
        body.pack(padx=5, pady=5)
        self.buttonbox()
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.grab_set()
        (self.initial_focus or self).focus_set()
        self.wait_window(self)

    def body(self, master):
        pass

    def buttonbox(self):
        box = tk.Frame(self)
        tk.Button(box, text="OK", width=10, command=self.ok, default="active").pack(side="left", padx=5, pady=5)
        tk.Button(box, text="Cancel", width=10, command=self.cancel).pack(side="left", padx=5, pady=5)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)
        box.pack()

    def ok(self, event=None):
        if not self.validate():
            (self.initial_focus or self).focus_set()
            return
        self.withdraw()
        try:
            self.apply()
        finally:
            self.cancel()

    def cancel(self, event=None):
        if self.parent is not None:
            self.parent.focus_set()
        self.destroy()

    def validate(self):
        return True

    def apply(self):
        pass
