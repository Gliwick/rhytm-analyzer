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
        # Two rows also fit the application's minimum window width.
        for index, denominator in enumerate(definition.choices):
            selected = tk.BooleanVar(self, value=denominator in definition.initial)
            self.variables[denominator] = selected
            ttk.Checkbutton(self.controls, text=str(denominator), variable=selected).grid(
                row=index // 4, column=index % 4, sticky="w")
            selected.trace_add("write", self._changed)

        self.custom_enabled = tk.BooleanVar(self, value=False)
        self.custom = tk.StringVar(self)
        custom_row = (len(definition.choices) + 3) // 4
        ttk.Checkbutton(self.controls, text="Custom denominators",
                        variable=self.custom_enabled).grid(
            row=custom_row, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.custom_entry = ttk.Entry(self.controls, textvariable=self.custom)
        self.custom_entry.grid(row=custom_row + 1, column=0, columnspan=4,
                               sticky="ew", pady=(3, 0))
        self.custom_entry.grid_remove()
        self.controls.columnconfigure(tuple(range(4)), weight=1)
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
