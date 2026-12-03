"""Export onset timestamps and note values to CSV."""

import csv
from collections.abc import Sequence
from pathlib import Path

from rhythm.note_values import NoteValue


def format_time(microseconds: int) -> str:
    """Format microseconds as seconds, with minutes when needed."""
    seconds, milliseconds = divmod(round(microseconds / 1_000), 1_000)
    minutes, seconds = divmod(seconds, 60)
    if minutes:
        return f"{minutes}:{seconds:02d}.{milliseconds:03d}"
    return f"{seconds}.{milliseconds:03d}"


def export_notes_csv(path: str | Path, timestamps: Sequence[int], notes: Sequence[NoteValue],
                     *, excel_compatible: bool = False,
                     onset_numbers: Sequence[int] | None = None) -> None:
    """Write the displayed onset and note values to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as file:
        if excel_compatible:
            # Excel otherwise chooses the separator from the system's regional settings.
            file.write("sep=,\r\n")
        writer = csv.writer(file)
        writer.writerow(("Onset", "Timestamp ([m:]ss.mmm)", "Note value (beats)"))
        numbers = onset_numbers if onset_numbers is not None else range(1, len(notes) + 1)
        for number, timestamp, note in zip(numbers, timestamps, notes):
            value = f"{note.numerator}/{note.denominator}"
            if excel_compatible:
                # A text formula prevents Excel from interpreting fractions as dates.
                value = f'="{value}"'
            writer.writerow((number, format_time(timestamp), value))
