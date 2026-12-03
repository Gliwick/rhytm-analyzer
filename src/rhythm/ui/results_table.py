"""Scrollable onset and note-value table."""

from collections.abc import Sequence
from fractions import Fraction
import tkinter as tk
from tkinter import ttk

from rhythm.csv_export import format_time
from rhythm.note_values import beat_positions


class ResultsTable(ttk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.tree = ttk.Treeview(
            self, columns=("milliseconds", "note", "position"), show="headings",
            selectmode="extended",
        )
        self.tree.heading("milliseconds", text="Onset timestamp ([m:]ss.mmm)")
        self.tree.heading("note", text="Interval (beats)")
        self.tree.heading("position", text="Position (beats)")
        self.tree.column("note", width=150, anchor="center")
        self.tree.column("position", width=150, anchor="center")
        self.tree.column("milliseconds", width=320, anchor="center")
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())

    def selected_indices(self) -> list[int]:
        """Return selected row indices in display order."""
        selected = set(self.tree.selection())
        return [i for i, item in enumerate(self.tree.get_children()) if item in selected]

    def show_notes(self, timestamps: Sequence[int], notes: Sequence[Fraction]) -> None:
        self.clear()
        for timestamp, note, position in zip(timestamps, notes, beat_positions(notes)):
            self.tree.insert("", "end", values=(format_time(timestamp),
                                                f"{note.numerator}/{note.denominator}",
                                                f"{position.numerator}/{position.denominator}"))
