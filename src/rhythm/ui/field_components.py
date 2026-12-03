"""Reusable inputs that render field definitions and their validation feedback."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from rhythm.ui.fields import BeatFractionField, DenominatorField, FrameTiming, NumericField


class FieldComponent(ttk.Frame):
    """Share labeling, edit notifications, previews, and wrapped inline errors."""

    def __init__(self, parent: tk.Misc, label: str, *, has_preview: bool = False,
                 on_change: Callable[[], None] | None = None) -> None:
        super().__init__(parent)
        self.on_change = on_change
        self.feedback_enabled = True
        self._setting_raw = False
        self.columnconfigure(0, weight=1)
        ttk.Label(self, text=label).grid(row=0, column=0, sticky="w")
        self.controls = ttk.Frame(self)
        self.controls.grid(row=1, column=0, sticky="ew", pady=(3, 0))
        self.preview = tk.StringVar(self)
        self.error = tk.StringVar(self)
        self.has_preview = has_preview
        self.error_label = ttk.Label(self, textvariable=self.error, foreground="#b42318",
                                     wraplength=200, justify="left")
        self.bind("<Configure>", self._resize_feedback)

    def _resize_feedback(self, event: tk.Event) -> None:
        self.error_label.configure(wraplength=max(80, event.width))

    def add_preview(self) -> None:
        if self.has_preview:
            ttk.Label(self.controls, textvariable=self.preview).pack(side="left", padx=(8, 0))

    def preview_text(self) -> str:
        raise NotImplementedError

    def refresh(self) -> None:
        preview, error = "", ""
        if self.feedback_enabled:
            try:
                preview = self.preview_text()
            except ValueError as invalid:
                error = str(invalid)
                preview = "— ms" if self.has_preview else ""
        self.preview.set(preview)
        self.error.set(error)
        if error:
            self.error_label.grid(row=2, column=0, sticky="ew", pady=(3, 0))
        else:
            self.error_label.grid_remove()

    def _changed(self, *_args: object) -> None:
        if self._setting_raw:
            return
        self.refresh()
        if self.on_change is not None:
            self.on_change()

    def set_feedback_enabled(self, enabled: bool) -> None:
        self.feedback_enabled = enabled
        self.refresh()


class EntryField(FieldComponent):
    """A numeric or frame entry with definition-driven feedback."""

    def __init__(self, parent: tk.Misc, definition: NumericField, *, initial: str | None = None,
                 width: int = 7, on_change: Callable[[], None] | None = None) -> None:
        super().__init__(parent, definition.display_label,
                         has_preview=definition.has_preview, on_change=on_change)
        self.definition = definition
        self.timing: FrameTiming | None = None
        self.variable = tk.StringVar(self, value=definition.initial if initial is None else initial)
        self.entry = ttk.Entry(self.controls, textvariable=self.variable, width=width)
        self.entry.pack(side="left")
        self.add_preview()
        self.variable.trace_add("write", self._changed)
        self.refresh()

    def raw_value(self) -> str:
        return self.variable.get()

    def read(self) -> float | int | None:
        return self.definition.parse(self.raw_value(), self.timing)

    def preview_text(self) -> str:
        return self.definition.preview(self.raw_value(), self.timing)

    def set_timing(self, timing: FrameTiming | None) -> None:
        self.timing = timing
        self.refresh()


class FractionField(FieldComponent):
    """A beat fraction input, retaining both raw parts while they are edited."""

    def __init__(self, parent: tk.Misc, definition: BeatFractionField, *,
                 initial: tuple[str, str], on_change: Callable[[], None] | None = None) -> None:
        super().__init__(parent, definition.display_label, has_preview=definition.has_preview,
                         on_change=on_change)
        self.definition = definition
        self.bpm: float | None = None
        self.denominators: tuple[int, ...] | None = None
        self.numerator = tk.StringVar(self, value=initial[0])
        self.denominator = tk.StringVar(self, value=initial[1])
        ttk.Entry(self.controls, textvariable=self.numerator, width=4).pack(side="left")
        ttk.Label(self.controls, text="/").pack(side="left")
        ttk.Entry(self.controls, textvariable=self.denominator, width=5).pack(side="left")
        self.add_preview()
        for variable in (self.numerator, self.denominator):
            variable.trace_add("write", self._changed)
        self.refresh()

    def raw_value(self) -> tuple[str, str]:
        return self.numerator.get(), self.denominator.get()

    def set_raw(self, raw: tuple[str, str]) -> None:
        # Changing both parts is one edit, avoiding intermediate timing callbacks.
        self._setting_raw = True
        try:
            self.numerator.set(raw[0])
            self.denominator.set(raw[1])
        finally:
            self._setting_raw = False
        self._changed()

    def set_context(self, bpm: float | None, denominators: tuple[int, ...] | None) -> None:
        self.bpm, self.denominators = bpm, denominators
        self.refresh()

    def preview_text(self) -> str:
        return self.definition.preview(self.raw_value(), self.bpm, self.denominators)

    def read_timing(self) -> FrameTiming | None:
        if self.bpm is None or self.denominators is None:
            return None
        return self.definition.timing(self.raw_value(), self.bpm, self.denominators)


class DenominatorSelection(FieldComponent):
    """Selected note denominators, with the same inline feedback as entries."""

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
        self.refresh()

    def raw_value(self) -> tuple[int, ...]:
        return tuple(d for d, variable in self.variables.items() if variable.get())

    def read(self) -> tuple[int, ...]:
        return self.definition.validate(self.raw_value())

    def preview_text(self) -> str:
        self.read()
        return ""
