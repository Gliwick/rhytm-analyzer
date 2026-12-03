"""Export onset timestamps and note values to CSV."""

import csv
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path

from rhythm.note_values import beat_positions


def format_beats(value: Fraction) -> str:
    """Format beats as an integer, proper fraction, or mixed fraction."""
    whole, remainder = divmod(abs(value.numerator), value.denominator)
    if not whole or not remainder:
        return str(value)
    sign = "-" if value < 0 else ""
    return f"{sign}{whole} {remainder}/{value.denominator}"


def format_time(microseconds: int) -> str:
    """Format microseconds as seconds, with minutes when needed."""
    seconds, milliseconds = divmod(round(microseconds / 1_000), 1_000)
    minutes, seconds = divmod(seconds, 60)
    if minutes:
        return f"{minutes}:{seconds:02d}.{milliseconds:03d}"
    return f"{seconds}.{milliseconds:03d}"


def export_notes_csv(path: str | Path, timestamps: Sequence[int], notes: Sequence[Fraction],
                     *, excel_compatible: bool = False,
                     positions: Sequence[Fraction] | None = None) -> None:
    """Write timestamps, beat intervals, and cumulative beat positions to CSV.

    Supply original positions when exporting a subset of the intervals.
    """
    with open(path, "w", newline="", encoding="utf-8") as file:
        if excel_compatible:
            # Excel otherwise chooses the separator from the system's regional settings.
            file.write("sep=,\r\n")
        writer = csv.writer(file)
        writer.writerow(("Onset timestamp ([m:]ss.mmm)", "Interval (beats)", "Position (beats)"))
        if positions is None:
            positions = beat_positions(notes)
        for timestamp, note, position in zip(timestamps, notes, positions):
            value = format_beats(note)
            position_value = format_beats(position)
            if excel_compatible:
                # A text formula prevents Excel from interpreting fractions as dates.
                value = f'="{value}"'
                position_value = f'="{position_value}"'
            writer.writerow((format_time(timestamp), value, position_value))
