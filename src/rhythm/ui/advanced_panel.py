"""Advanced detector fields and their nominal timing previews."""

import tkinter as tk
from tkinter import ttk

from rhythm.ui.fields import ADVANCED_FIELDS, FrameTiming
from rhythm.ui.field_components import EntryField


# Placement belongs to the panel; field behavior and labels belong to definitions.
FIELD_LAYOUT = ((0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 1, 1), (2, 0, 1), (3, 0, 2))


class AdvancedPanel(ttk.Frame):
    """Arrange advanced fields and control their visibility."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.enabled = tk.BooleanVar(self, value=False)
        ttk.Checkbutton(self, text="Advanced options", variable=self.enabled).pack(anchor="w")
        self.body = ttk.Frame(self)
        self.body.columnconfigure((0, 1), weight=1, uniform="advanced")
        self.fields: dict[str, EntryField] = {}
        for definition, (row, column, span) in zip(ADVANCED_FIELDS.values(), FIELD_LAYOUT, strict=True):
            field = EntryField(self.body, definition)
            field.grid(row=row, column=column, columnspan=span,
                       sticky="new", padx=(0, 12), pady=(6, 0))
            self.fields[definition.name] = field
        self.help_label = ttk.Label(
            self.body, wraplength=620, justify="left",
            text="Blank pre max and wait use frames nearest 30 ms, capped at minimum note frames minus one. Other blanks use librosa defaults.",
        )
        self.help_label.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.body.bind("<Configure>", self._resize_help)
        self.enabled.trace_add("write", self.toggle)
        self.toggle()

    def _resize_help(self, event: tk.Event) -> None:
        self.help_label.configure(wraplength=max(80, event.width))

    def toggle(self, *_args: object) -> None:
        enabled = self.enabled.get()
        for field in self.fields.values():
            field.set_feedback_enabled(enabled)
        if enabled:
            self.body.pack(fill="x", pady=(6, 0))
        else:
            self.body.pack_forget()

    def raw_values(self) -> dict[str, str]:
        return {name: field.raw_value() for name, field in self.fields.items()}

    def set_timing(self, timing: FrameTiming | None) -> None:
        for field in self.fields.values():
            field.set_timing(timing)
