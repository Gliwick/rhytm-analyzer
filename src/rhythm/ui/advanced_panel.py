"""Advanced detector fields and their nominal timing previews."""

import tkinter as tk
from tkinter import ttk

from rhythm.settings import FrameTiming, frame_preview


# name, label, row, column, column span; delta is the only unitless field.
FIELDS = (
    ("pre_max", "Pre max (frames)", 0, 0, 1),
    ("post_max", "Post max (frames)", 0, 1, 1),
    ("pre_avg", "Pre avg (frames)", 1, 0, 1),
    ("post_avg", "Post avg (frames)", 1, 1, 1),
    ("delta", "Delta", 2, 0, 1),
    ("wait", "Wait (frames)", 3, 0, 2),
)


class AdvancedPanel(ttk.Frame):
    """Own the visibility toggle, raw inputs, and frame-duration previews."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.enabled = tk.BooleanVar(self, value=False)
        ttk.Checkbutton(self, text="Advanced options", variable=self.enabled,
                        command=self.toggle).pack(anchor="w")
        self.body = ttk.Frame(self)
        self.fields: dict[str, tk.StringVar] = {}
        self.ms_displays: dict[str, tk.StringVar] = {}
        self.timing: FrameTiming | None = None
        for name, label, row, column, span in FIELDS:
            field = ttk.Frame(self.body)
            field.grid(row=row, column=column, columnspan=span,
                       sticky="w", padx=(0, 12), pady=(4, 0))
            ttk.Label(field, text=label).pack(side="left")
            variable = tk.StringVar(self)
            self.fields[name] = variable
            ttk.Entry(field, textvariable=variable, width=7).pack(side="left", padx=(5, 0))
            if name != "delta":
                display = tk.StringVar(self)
                self.ms_displays[name] = display
                ttk.Label(field, textvariable=display).pack(side="left", padx=(5, 0))
            variable.trace_add("write", self.update_previews)
        ttk.Label(
            self.body, wraplength=620,
            text="Blank pre max and wait use frames nearest 30 ms, capped at minimum note frames minus one. Other blanks use librosa defaults.",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.update_previews()

    def toggle(self) -> None:
        if self.enabled.get():
            self.body.pack(fill="x", pady=(6, 0))
        else:
            self.body.pack_forget()

    def raw_values(self) -> dict[str, str]:
        return {name: variable.get() for name, variable in self.fields.items()}

    def set_timing(self, timing: FrameTiming | None) -> None:
        self.timing = timing
        self.update_previews()

    def update_previews(self, *_args: object) -> None:
        for name, display in self.ms_displays.items():
            display.set(frame_preview(name, self.fields[name].get(), self.timing))
