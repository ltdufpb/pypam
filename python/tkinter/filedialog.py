"""Windows to choose files, among those of the student in PyPAM."""

import fnmatch
import os
import tkinter as tk
from tkinter import messagebox

from ._dialog import ask, buttons


def _choose(title, options, kind):
    def build(window, close):
        place = [os.path.abspath(options.get("initialdir") or ".")]
        top = tk.Frame(window)
        top.pack(fill="x", padx=12, pady=(12, 4))
        where = tk.Label(top, anchor="w")
        where.pack(side="left", fill="x", expand=True)
        area = tk.Frame(window)
        area.pack(fill="both", expand=True, padx=12)
        bar = tk.Scrollbar(area)
        bar.pack(side="right", fill="y")
        items = tk.Listbox(area, width=46, height=12, yscrollcommand=bar.set, selectmode="extended" if kind == "several" else "browse")
        items.pack(side="left", fill="both", expand=True)
        bar.config(command=items.yview)
        name = tk.Entry(window)
        if kind != "folder":
            name.pack(fill="x", padx=12, pady=6)
            name.insert(0, options.get("initialfile") or "")
        types = options.get("filetypes") or ()
        patterns = [pattern for _, one in types for pattern in ((one.split() if isinstance(one, str) else one))]
        patterns = ["*" + pattern if pattern.startswith(".") else pattern.replace("*.*", "*") for pattern in patterns] or ["*"]

        def show():
            where.config(text=place[0])
            items.delete(0, "end")
            entries = sorted(os.scandir(place[0]), key=lambda entry: (entry.is_file(), entry.name.lower()))
            if place[0] not in ("/", "/app"):
                items.insert("end", "../")
            for entry in entries:
                if entry.is_dir():
                    items.insert("end", entry.name + "/")
                elif kind != "folder" and any(fnmatch.fnmatch(entry.name.lower(), pattern.lower()) for pattern in patterns):
                    items.insert("end", entry.name)

        def chosen(event=None):
            names = [items.get(i) for i in items.curselection() if not items.get(i).endswith("/")]
            if names:
                name.delete(0, "end")
                name.insert(0, "; ".join(names))

        def enter(event=None):
            picked = items.curselection()
            if picked and items.get(picked[0]).endswith("/"):
                place[0] = os.path.normpath(os.path.join(place[0], items.get(picked[0])))
                show()
            else:
                accept()

        def accept(event=None):
            if kind == "folder":
                picked = items.curselection()
                return close(os.path.normpath(os.path.join(place[0], items.get(picked[0]))) if picked else place[0])
            names = [part.strip() for part in name.get().split(";") if part.strip()]
            if not names:
                return
            paths = [os.path.join(place[0], one) for one in names]
            if kind == "save":
                extension = options.get("defaultextension") or ""
                if extension and not os.path.splitext(paths[0])[1]:
                    paths[0] += extension if extension.startswith(".") else "." + extension
                if os.path.exists(paths[0]) and not messagebox.askyesno("Substituir?", f"{os.path.basename(paths[0])} já existe. Substituir?", parent=window):
                    return
            elif not all(map(os.path.isfile, paths)):
                messagebox.showerror("Arquivo não encontrado", "Este arquivo não existe.", parent=window)
                return
            close(tuple(paths) if kind == "several" else paths[0])
        items.bind("<<ListboxSelect>>", chosen)
        items.bind("<Double-Button-1>", enter)
        items.bind("<Return>", enter)
        name.bind("<Return>", accept)
        buttons(window, [("Salvar" if kind == "save" else "Abrir", accept), ("Cancelar", close)], close)
        show()
        return items if kind == "folder" else name
    return ask(options.get("title") or title, build, options.get("parent")) or (() if kind == "several" else "")


def askopenfilename(**options):
    return _choose("Abrir", options, "one")


def askopenfilenames(**options):
    return _choose("Abrir", options, "several")


def asksaveasfilename(**options):
    return _choose("Salvar", options, "save")


def askdirectory(**options):
    return _choose("Escolher pasta", options, "folder")


def askopenfile(mode="r", **options):
    name = askopenfilename(**options)
    return open(name, mode) if name else None


def askopenfiles(mode="r", **options):
    return [open(name, mode) for name in askopenfilenames(**options)]


def asksaveasfile(mode="w", **options):
    name = asksaveasfilename(**options)
    return open(name, mode) if name else None
