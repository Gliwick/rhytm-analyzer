"""Scrollable onset and note-value table."""

from collections.abc import Sequence
import tkinter as tk
from tkinter import ttk

from rhythm.csv_export import format_time
from rhythm.note_values import NoteValue


class ResultsTable(ttk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.tree = ttk.Treeview(
            self, columns=("number", "milliseconds", "note"), show="headings",
            selectmode="extended",
        )
        self.tree.heading("number", text="Onset")
        self.tree.heading("milliseconds", text="Timestamp ([m:]ss.mmm)")
        self.tree.heading("note", text="Note value (beats)")
        self.tree.column("note", width=150, anchor="center")
        self.tree.column("number", width=90, stretch=False, anchor="center")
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

    def show_notes(self, timestamps: Sequence[int], notes: Sequence[NoteValue]) -> None:
        self.clear()
        for number, (timestamp, note) in enumerate(zip(timestamps, notes), start=1):
            self.tree.insert("", "end", values=(number, format_time(timestamp),
                                                f"{note.numerator}/{note.denominator}"))
