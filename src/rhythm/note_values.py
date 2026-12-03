"""Convert onset timestamps into approximated note values."""

from dataclasses import dataclass
from collections.abc import Sequence
from fractions import Fraction


@dataclass(frozen=True)
class NoteValue:
    """A note duration expressed as a fraction of a beat and in microseconds."""

    numerator: int
    denominator: int
    microseconds: int


def _nearest_fraction(candidates: Sequence[Fraction], duration_beats: float) -> Fraction:
    """Pick the nearest fraction, preferring the shorter value on a tie."""
    return min(candidates, key=lambda f: (abs(float(f) - duration_beats), f))


def possible_note_values(bpm: float, denominators: tuple[int, ...]) -> list[NoteValue]:
    """Build the sorted, deduplicated fractions of a beat in (0, 2]."""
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
    beat, complete two-beat portions, and an allowed fraction for the remainder.
    A corrected duration that rounds to zero is invalid.
    """
    import math

    values = possible_note_values(bpm, denominators)
    if not math.isfinite(offset_ms) or offset_ms < 0:
        raise ValueError("Offset must be a non-negative finite number.")
    onsets = [t for t in timestamps if offset_ms * 1_000 <= t]
    accumulated = Fraction(0)
    anchor = onsets[0] if onsets else 0
    beat_us = 60_000_000 / bpm
    fractions = [Fraction(0), *[Fraction(value.numerator, value.denominator) for value in values]]
    result = []
    for onset in onsets[1:]:
        duration = onset - anchor - float(accumulated) * beat_us
        until_beat = (-accumulated) % 1
        duration_beats = duration / beat_us
        if duration_beats <= until_beat:
            candidates = [*fractions, until_beat]
            fraction = _nearest_fraction(candidates, duration_beats)
        else:
            portions, remainder = divmod(duration_beats - float(until_beat), 2)
            rounded_remainder = _nearest_fraction(fractions, remainder)
            fraction = until_beat + 2 * int(portions) + rounded_remainder
        if fraction == 0:
            raise ValueError("Duration rounds to zero.")
        result.append(NoteValue(fraction.numerator, fraction.denominator,
                                round(float(fraction) * beat_us)))
        accumulated += fraction
    return result
