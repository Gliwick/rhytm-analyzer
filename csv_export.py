"""Export onset timestamps and note values to CSV."""

import csv
from collections.abc import Sequence
from pathlib import Path

from note_values import NoteValue


def format_time(microseconds: int) -> str:
    """Format microseconds as seconds, with minutes when needed."""
    seconds, milliseconds = divmod(round(microseconds / 1_000), 1_000)
    minutes, seconds = divmod(seconds, 60)
    if minutes:
        return f"{minutes}:{seconds:02d}.{milliseconds:03d}"
    return f"{seconds}.{milliseconds:03d}"


def export_notes_csv(path: str | Path, timestamps: Sequence[int], notes: Sequence[NoteValue]) -> None:
    """Write the displayed onset and note values to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as file:
        # Excel otherwise chooses the separator from the system's regional settings.
        file.write("sep=,\r\n")
        writer = csv.writer(file)
        writer.writerow(("Onset", "Timestamp ([m:]ss.mmm)", "Note value (beats)"))
        for number, (timestamp, note) in enumerate(zip(timestamps, notes), start=1):
            writer.writerow((number, format_time(timestamp),
                             f"{note.numerator}/{note.denominator}"))
