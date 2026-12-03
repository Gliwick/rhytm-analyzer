"""Tempo, offset, note subdivisions, and hop settings."""

import tkinter as tk
from tkinter import ttk

from rhythm.ui.denominator_field import DENOMINATORS
from rhythm.ui.denominator_selection import DenominatorSelection
from rhythm.ui.fields import BPM, HOP, OFFSET
from rhythm.ui.settings import AnalysisSettings, parse_settings
from rhythm.ui.advanced_panel import AdvancedPanel
from rhythm.ui.field_components import EntryField, FractionField


class SettingsPanel(ttk.Frame):
    """Arrange setting components and coordinate their timing dependencies."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        basic = ttk.Frame(self)
        basic.pack(fill="x")
        basic.columnconfigure((0, 1), weight=1, uniform="basic")
        tempo = ttk.Frame(basic)
        tempo.grid(row=0, column=0, columnspan=2, sticky="w")
        self.bpm = EntryField(tempo, BPM, width=10, inline_label=True)
        self.bpm.pack(side="left", anchor="n")
        self.offset = EntryField(tempo, OFFSET, width=10, inline_label=True)
        self.offset.pack(side="left", anchor="n")
        self.denominators = DenominatorSelection(basic, DENOMINATORS)
        self.denominators.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self._default_hop = HOP.default(self.denominators.read())
        self.hop = FractionField(basic, HOP, initial=self._default_hop)
        self.hop.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.advanced = AdvancedPanel(self)
        self.advanced.pack(fill="x", pady=(10, 0))
        self._updating_default = False
        self.bpm.on_change = self.update_timing
        self.hop.on_change = self.update_timing
        self.denominators.on_change = self.update_default_hop
        self.update_timing()

    def selected_denominators(self) -> tuple[int, ...]:
        return self.denominators.read()

    def update_default_hop(self) -> None:
        try:
            new_default = HOP.default(self.selected_denominators())
        except ValueError:
            new_default = ("", "")
        self._updating_default = True
        try:
            if self.hop.raw_value() == self._default_hop:
                self.hop.set_raw(new_default)
            self._default_hop = new_default
        finally:
            self._updating_default = False
        self.update_timing()

    def update_timing(self) -> None:
        if self._updating_default:
            return
        # Read dependencies separately so each error stays beside its own input.
        try:
            bpm = self.bpm.read()
        except ValueError:
            bpm = None
        try:
            denominators = self.denominators.read()
        except ValueError:
            denominators = None
        self.hop.set_context(bpm, denominators)
        try:
            timing = self.hop.read_timing()
        except ValueError:
            timing = None
        self.advanced.set_timing(timing)

    def read_settings(self) -> AnalysisSettings:
        numerator, denominator = self.hop.raw_value()
        return parse_settings(
            self.bpm.raw_value(), self.offset.raw_value(), self.selected_denominators(),
            numerator, denominator, self.advanced.enabled.get(), self.advanced.raw_values())
