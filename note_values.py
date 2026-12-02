"""Convert onset timestamps into approximated note values."""

from dataclasses import dataclass
from collections.abc import Sequence


@dataclass(frozen=True)
class NoteValue:
    """A note duration expressed as a fraction of a beat and in microseconds."""

    numerator: int
    denominator: int
    microseconds: int


def possible_note_values(bpm: float, denominators: tuple[int, ...]) -> list[NoteValue]:
    """Build the sorted, deduplicated fractions of a beat in (0, 2]."""
    from fractions import Fraction
    import math

    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError("BPM must be a positive finite number.")
    if not denominators or any(d <= 0 for d in denominators):
        raise ValueError("Select at least one positive denominator.")
    fractions = sorted({Fraction(n, d) for d in denominators for n in range(1, 2 * d + 1)})
    beat_us = 60_000_000 / bpm
    return [NoteValue(f.numerator, f.denominator, round(float(f) * beat_us)) for f in fractions]


def note_values(
    timestamps: Sequence[int], bpm: float, denominators: tuple[int, ...], offset_ms: float = 0
) -> list[NoteValue]:
    """Approximate note durations, correcting accumulated error at each onset.

    Offset is the analysis start relative to the file, in milliseconds. Onsets
    before it are ignored. The first retained onset anchors the accumulated
    note duration; each subsequent onset is matched relative to that running
    total. For durations over two beats, the remainder is matched and added
    back to the complete two-beat portions.
    """
    from bisect import bisect_left
    from fractions import Fraction
    import math

    values = possible_note_values(bpm, denominators)
    if not math.isfinite(offset_ms) or offset_ms < 0:
        raise ValueError("Offset must be a non-negative finite number.")
    onsets = [t for t in timestamps if offset_ms * 1_000 <= t]
    accumulated = onsets[0] if onsets else 0
    positions = [value.microseconds for value in values]
    two_beats = 120_000_000 / bpm
    result = []
    for onset in onsets[1:]:
        duration = onset - accumulated
        whole_parts = 0
        target = duration
        if duration > two_beats:
            whole_parts, target = divmod(duration, two_beats)
            whole_parts = int(whole_parts)
            if target == 0:
                result.append(NoteValue(whole_parts * 2, 1, round(whole_parts * two_beats)))
                accumulated += result[-1].microseconds
                continue
        index = bisect_left(positions, target)
        if index == len(values):
            index -= 1
        elif index and target - positions[index - 1] <= positions[index] - target:
            index -= 1
        matched = values[index]
        if whole_parts:
            fraction = Fraction(matched.numerator, matched.denominator) + 2 * whole_parts
            result.append(NoteValue(
                fraction.numerator, fraction.denominator,
                round(float(fraction) * 60_000_000 / bpm),
            ))
        else:
            result.append(matched)
        accumulated += result[-1].microseconds
    return result
