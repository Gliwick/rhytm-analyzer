"""Tempo, offset, note subdivisions, and hop settings."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from rhythm.settings import AnalysisSettings, default_hop, frame_timing, parse_bpm, parse_settings
from rhythm.ui.advanced_panel import AdvancedPanel


class SettingsPanel(ttk.Frame):
    """Own settings variables and notify the app when an update is requested."""

    def __init__(self, parent: tk.Misc, *, on_update: Callable[[], None]) -> None:
        super().__init__(parent)
        basic = ttk.Frame(self)
        basic.pack(fill="x")
        ttk.Label(basic, text="BPM").grid(row=0, column=0, sticky="w")
        self.bpm = tk.StringVar(self, value="120")
        ttk.Entry(basic, textvariable=self.bpm, width=10).grid(row=0, column=1, padx=(6, 16))
        ttk.Label(basic, text="Offset (ms)").grid(row=0, column=2, sticky="w")
        self.offset = tk.StringVar(self, value="0")
        ttk.Entry(basic, textvariable=self.offset, width=10).grid(row=0, column=3, padx=6)
        self.update_button = ttk.Button(basic, text="Update notes", command=on_update)
        self.update_button.grid(row=0, column=4, padx=10)
        ttk.Label(basic, text="Denominators").grid(row=1, column=0, sticky="w", pady=(10, 0))
        denominator_frame = ttk.Frame(basic)
        denominator_frame.grid(row=1, column=1, columnspan=4, sticky="w", pady=(10, 0))
        self.denominators: dict[int, tk.BooleanVar] = {}
        for denominator in (2, 3, 4, 5, 6, 8, 12, 16):
            selected = tk.BooleanVar(self, value=denominator == 12)
            self.denominators[denominator] = selected
            ttk.Checkbutton(denominator_frame, text=str(denominator), variable=selected).pack(side="left")

        self.hop_numerator = tk.StringVar(self, value="1")
        self.hop_denominator = tk.StringVar(self, value="12")
        self._default_hop = ("1", "12")
        hop_field = ttk.Frame(basic)
        hop_field.grid(row=2, column=0, columnspan=5, sticky="w", pady=(10, 0))
        ttk.Label(hop_field, text="Hop length (beats)").pack(side="left")
        ttk.Entry(hop_field, textvariable=self.hop_numerator, width=4).pack(side="left", padx=(5, 0))
        ttk.Label(hop_field, text="/").pack(side="left")
        ttk.Entry(hop_field, textvariable=self.hop_denominator, width=5).pack(side="left")
        self.hop_ms_display = tk.StringVar(self)
        ttk.Label(hop_field, textvariable=self.hop_ms_display).pack(side="left", padx=(8, 0))

        self.advanced = AdvancedPanel(self)
        self.advanced.pack(fill="x", pady=(10, 0))
        # Use one denominator callback so defaults settle before previews refresh.
        for selected in self.denominators.values():
            selected.trace_add("write", self.update_default_hop)
        for variable in (self.bpm, self.hop_numerator, self.hop_denominator):
            variable.trace_add("write", self.update_timing)
        self.update_timing()

    def selected_denominators(self) -> tuple[int, ...]:
        return tuple(d for d, selected in self.denominators.items() if selected.get())

    def update_default_hop(self, *_args: object) -> None:
        current = (self.hop_numerator.get(), self.hop_denominator.get())
        new_default = default_hop(self.selected_denominators())
        if current == self._default_hop:
            self.hop_numerator.set(new_default[0])
            self.hop_denominator.set(new_default[1])
        self._default_hop = new_default
        self.update_timing()

    def update_timing(self, *_args: object) -> None:
        try:
            timing = frame_timing(self.hop_numerator.get(), self.hop_denominator.get(),
                                  parse_bpm(self.bpm.get()), self.selected_denominators())
        except ValueError:
            timing = None
        self.hop_ms_display.set("— ms" if timing is None else f"{timing.hop_ms:.3f} ms")
        self.advanced.set_timing(timing)

    def read_settings(self) -> AnalysisSettings:
        return parse_settings(
            self.bpm.get(), self.offset.get(), self.selected_denominators(),
            self.hop_numerator.get(), self.hop_denominator.get(),
            self.advanced.enabled.get(), self.advanced.raw_values())

    def set_busy(self, busy: bool) -> None:
        self.update_button.configure(state="disabled" if busy else "normal")
