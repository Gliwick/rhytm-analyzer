"""Export onset timestamps and note values to CSV."""

import csv
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path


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
                     end_timestamps: Sequence[int] | None = None) -> None:
    """Write start times, time intervals, beat intervals, and end times to CSV.

    Timestamps include the final endpoint. Supply original end timestamps when
    exporting a subset of the intervals.
    """
    with open(path, "w", newline="", encoding="utf-8") as file:
        if excel_compatible:
            # Excel otherwise chooses the separator from the system's regional settings.
            file.write("sep=,\r\n")
        writer = csv.writer(file)
        writer.writerow(("Start ([m:]ss.mmm)", "Interval (time)",
                         "Interval (beats)", "End ([m:]ss.mmm)"))
        if end_timestamps is None:
            end_timestamps = timestamps[1:]
        for start, end, note in zip(timestamps, end_timestamps, notes):
            value = format_beats(note)
            if excel_compatible:
                # A text formula prevents Excel from interpreting fractions as dates.
                value = f'="{value}"'
            writer.writerow((format_time(start), format_time(end - start),
                             value, format_time(end)))
