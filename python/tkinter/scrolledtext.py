"""A Text with a scrollbar."""

import tkinter as tk


class ScrolledText(tk.Text):
    def __init__(self, master=None, **options):
        self.frame = tk.Frame(master)
        self.vbar = tk.Scrollbar(self.frame)
        self.vbar.pack(side="right", fill="y")
        options.setdefault("yscrollcommand", self.vbar.set)
        super().__init__(self.frame, **options)
        self.pack(side="left", fill="both", expand=True)
        self.vbar["command"] = self.yview
        # The place of the text in the window is the place of the frame.
        for name in ("pack", "grid", "place"):
            for ending in ("", "_configure", "_forget", "_info"):
                setattr(self, name + ending, getattr(self.frame, name + ending))
        self.forget = self.frame.pack_forget

    def destroy(self):
        super().destroy()
        self.frame.destroy()
