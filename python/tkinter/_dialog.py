"""A window with a question, which waits for the answer."""

import tkinter as tk


def ask(title, build, parent=None):
    """build(window, close) puts the widgets, calls close(answer), and returns the one that receives the focus."""
    temporary = tk._default_root is None
    root = parent or tk._get_default_root()
    if temporary:
        root.withdraw()
    before, focus = tk.app.modal, tk.app.focus
    window, answer = tk.Toplevel(root), []
    window.title(title or "")

    def close(value=None):
        answer.append(value)
        window.destroy()
    window.protocol("WM_DELETE_WINDOW", close)
    window._above_modal = True
    first = build(window, close)
    window.bind("<Escape>", lambda event: close())
    window.grab_set()
    (first or window).focus_set()
    window.wait_window()
    tk.app.modal = before if before is not None and before._alive else None
    if focus is not None and focus._alive:
        focus.focus_set()
    if temporary:
        root.destroy()
    return answer[0] if answer else None


def buttons(window, options, close):
    """A row of buttons. options: [(text, action)]. The first one also answers to Enter."""
    row = tk.Frame(window)
    row.pack(side="bottom", pady=(4, 12), padx=12)
    for number, (text, action) in enumerate(options):
        tk.Button(row, text=text, width=max(8, len(text)), command=action).pack(side="left", padx=5)
    return row
