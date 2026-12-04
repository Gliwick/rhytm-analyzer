"""Scrollable onset and note-value table."""

from collections.abc import Sequence
from fractions import Fraction
import tkinter as tk
from tkinter import ttk

from rhythm.csv_export import format_beats, format_time
from rhythm.note_values import beat_positions


class ResultsTable(ttk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.tree = ttk.Treeview(
            self, columns=("start", "interval", "note", "end"), show="headings",
            selectmode="extended",
        )
        self.tree.heading("start", text="Start ([m:]ss.mmm)")
        self.tree.heading("interval", text="Interval (time)")
        self.tree.heading("note", text="Interval (beats)")
        self.tree.heading("end", text="End (beats)")
        for column in ("start", "interval", "note", "end"):
            self.tree.column(column, width=150, anchor="center")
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
        for start, end, note, position in zip(timestamps, timestamps[1:], notes,
                                               beat_positions(notes)):
            self.tree.insert("", "end", values=(format_time(start),
                                                format_time(end - start),
                                                format_beats(note),
                                                format_beats(position + note)))
