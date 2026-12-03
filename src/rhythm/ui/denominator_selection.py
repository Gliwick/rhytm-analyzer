"""Preset checkboxes and optional custom input for the denominator field."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from rhythm.ui.denominator_field import DenominatorField
from rhythm.ui.field_components import FieldComponent


class DenominatorSelection(FieldComponent):
    """Own denominator controls, parsing, and inline validation feedback."""

    def __init__(self, parent: tk.Misc, definition: DenominatorField, *,
                 on_change: Callable[[], None] | None = None) -> None:
        super().__init__(parent, definition.label, on_change=on_change)
        self.definition = definition
        self.variables: dict[int, tk.BooleanVar] = {}
        presets = ttk.Frame(self.controls)
        presets.grid(row=0, column=0, sticky="w")
        for denominator in definition.choices:
            selected = tk.BooleanVar(self, value=denominator in definition.initial)
            self.variables[denominator] = selected
            ttk.Checkbutton(presets, text=str(denominator), variable=selected).pack(
                side="left", padx=(0, 8))
            selected.trace_add("write", self._changed)

        self.custom_enabled = tk.BooleanVar(self, value=False)
        self.custom = tk.StringVar(self)
        ttk.Checkbutton(self.controls, text="Custom denominators",
                        variable=self.custom_enabled).grid(
            row=1, column=0, sticky="w", pady=(6, 0))
        self.custom_entry = ttk.Entry(self.controls, textvariable=self.custom)
        self.custom_entry.grid(row=2, column=0,
                               sticky="ew", pady=(3, 0))
        self.custom_entry.grid_remove()
        self.controls.columnconfigure(0, weight=1)
        self.custom_enabled.trace_add("write", self._toggle_custom)
        self.custom.trace_add("write", self._changed)
        self.refresh()

    def _toggle_custom(self, *_args: object) -> None:
        if self.custom_enabled.get():
            self.custom_entry.grid()
        else:
            self.custom_entry.grid_remove()
        self._changed()

    def raw_value(self) -> tuple[int, ...]:
        return tuple(d for d, variable in self.variables.items() if variable.get())

    def read(self) -> tuple[int, ...]:
        return self.definition.parse(self.raw_value(), self.custom.get(), self.custom_enabled.get())

    def preview_text(self) -> str:
        self.read()
        return ""
