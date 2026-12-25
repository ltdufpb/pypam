"""Windows with a message."""

import tkinter as tk

from ._dialog import ask, buttons

ERROR, INFO, QUESTION, WARNING = "error", "info", "question", "warning"
ABORTRETRYIGNORE, OK, OKCANCEL, RETRYCANCEL, YESNO, YESNOCANCEL = "abortretryignore", "ok", "okcancel", "retrycancel", "yesno", "yesnocancel"
ABORT, RETRY, IGNORE, CANCEL, YES, NO = "abort", "retry", "ignore", "cancel", "yes", "no"
NAMES = {"ok": "OK", "cancel": "Cancelar", "yes": "Sim", "no": "Não", "retry": "Repetir", "abort": "Abortar", "ignore": "Ignorar"}
CHOICES = {OK: ("ok",), OKCANCEL: ("ok", "cancel"), RETRYCANCEL: ("retry", "cancel"), YESNO: ("yes", "no"), YESNOCANCEL: ("yes", "no", "cancel"),
           ABORTRETRYIGNORE: ("abort", "retry", "ignore")}
ICONS = {ERROR: ("✕", "#c62828"), INFO: ("i", "#1565c0"), QUESTION: ("?", "#1565c0"), WARNING: ("!", "#e69100")}


def _show(title=None, message=None, _icon=None, _type=None, **options):
    icon, choices = options.get("icon", _icon) or INFO, CHOICES[str(options.get("type", _type) or OK)]

    def build(window, close):
        body = tk.Frame(window)
        body.pack(padx=16, pady=14, fill="both", expand=True)
        sign, color = ICONS.get(str(icon), ICONS[INFO])
        mark = tk.Canvas(body, width=36, height=36, highlightthickness=0)
        mark.create_oval(1, 1, 35, 35, fill=color, outline="")
        mark.create_text(18, 18, text=sign, fill="white", font=("Arial", 16, "bold"))
        mark.pack(side="left", padx=(0, 14), anchor="n")
        text = tk.Frame(body)
        text.pack(side="left", fill="both", expand=True)
        tk.Label(text, text=message or "", justify="left", anchor="w", wraplength=360, font=("Arial", 10, "bold") if options.get("detail") else "TkDefaultFont").pack(anchor="w")
        if options.get("detail"):
            tk.Label(text, text=options["detail"], justify="left", wraplength=360).pack(anchor="w", pady=(6, 0))
        buttons(window, [(NAMES[name], lambda name=name: close(name)) for name in choices], close)
        default = options.get("default") or choices[0]
        window.bind("<Return>", lambda event: close(default))

    answer = ask(title, build, options.get("parent"))
    return answer or ("cancel" if "cancel" in choices else "no" if "no" in choices else choices[-1])


def showinfo(title=None, message=None, **options):
    return _show(title, message, INFO, OK, **options)


def showwarning(title=None, message=None, **options):
    return _show(title, message, WARNING, OK, **options)


def showerror(title=None, message=None, **options):
    return _show(title, message, ERROR, OK, **options)


def askquestion(title=None, message=None, **options):
    return _show(title, message, QUESTION, YESNO, **options)


def askokcancel(title=None, message=None, **options):
    return _show(title, message, QUESTION, OKCANCEL, **options) == OK


def askyesno(title=None, message=None, **options):
    return _show(title, message, QUESTION, YESNO, **options) == YES


def askyesnocancel(title=None, message=None, **options):
    return {YES: True, NO: False}.get(_show(title, message, QUESTION, YESNOCANCEL, **options))


def askretrycancel(title=None, message=None, **options):
    return _show(title, message, WARNING, RETRYCANCEL, **options) == RETRY


class Message:
    def __init__(self, master=None, **options):
        self.options = options

    def show(self, **options):
        return _show(**{**self.options, **options})
