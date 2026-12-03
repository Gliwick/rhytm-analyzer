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
    total. A note crossing a beat is composed of the fraction up to that
    beat, whole beats, and an allowed fraction after the last beat. A
    corrected duration shorter than half the minimum allowed value is invalid.
    """
    from fractions import Fraction
    import math

    values = possible_note_values(bpm, denominators)
    if not math.isfinite(offset_ms) or offset_ms < 0:
        raise ValueError("Offset must be a non-negative finite number.")
    onsets = [t for t in timestamps if offset_ms * 1_000 <= t]
    accumulated = Fraction(0)
    anchor = onsets[0] if onsets else 0
    beat_us = 60_000_000 / bpm
    fractions = [Fraction(value.numerator, value.denominator) for value in values
                 if value.numerator < value.denominator]
    result = []
    for onset in onsets[1:]:
        duration = onset - anchor - float(accumulated) * beat_us
        if duration < values[0].microseconds / 2:
            raise ValueError("Duration is less than half the minimum allowed note value.")
        until_beat = (-accumulated) % 1
        # Before the next beat, retain the ordinary allowed note values.
        candidates = {f for f in fractions if f < until_beat}
        # Include the beat itself, then allowed subdivisions in nearby beats.
        whole = max(0, math.floor(duration / beat_us - float(until_beat)))
        for beats in {0, max(0, whole - 1), whole, whole + 1}:
            for remainder in [Fraction(0), *fractions]:
                candidate = until_beat + beats + remainder
                if candidate > 0:
                    candidates.add(candidate)
        fraction = min(candidates, key=lambda f: (abs(float(f) * beat_us - duration), f))
        result.append(NoteValue(fraction.numerator, fraction.denominator,
                                round(float(fraction) * beat_us)))
        accumulated += fraction
    return result
