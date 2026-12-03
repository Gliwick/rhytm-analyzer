"""Convert onset timestamps into approximated note values."""

from collections.abc import Callable, Sequence
from fractions import Fraction


def beat_positions(intervals: Sequence[Fraction]) -> list[Fraction]:
    """Return each interval's start position in beats, accumulated from zero."""
    positions = []
    position = Fraction(0)
    for interval in intervals:
        positions.append(position)
        position += interval
    return positions


def _nearest_fraction(candidates: Sequence[Fraction], duration_beats: float) -> Fraction:
    """Pick the nearest fraction, preferring the shorter value on a tie."""
    return min(candidates, key=lambda f: (abs(float(f) - duration_beats), f))


def possible_note_values(bpm: float, denominators: tuple[int, ...]) -> list[Fraction]:
    """Build the sorted, deduplicated fractions of a beat in (0, 2]."""
    import math

    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError("BPM must be a positive finite number.")
    if not denominators or any(d <= 0 for d in denominators):
        raise ValueError("Select at least one positive denominator.")
    fractions = sorted({Fraction(n, d) for d in denominators for n in range(1, 2 * d + 1)})
    return fractions


def _resolve_duration(
    onset: int, anchor: float, beat_us: float, fractions: Sequence[Fraction],
    *, index: int, log: Callable[[str], None],
) -> Fraction:
    """Quantize an onset's absolute position relative to the offset, in beats."""
    duration = onset - anchor
    full_beats, remainder_us = divmod(duration, beat_us)
    remainder_beats = remainder_us / beat_us
    rounded_remainder = _nearest_fraction(fractions, remainder_beats)
    position = int(full_beats) + rounded_remainder
    log(f"note_index={index}, onset_us={onset}, duration_us={duration!r}, "
        f"full_beats={int(full_beats)}, remainder_beats={remainder_beats!r}, "
        f"rounded_remainder={rounded_remainder}, position_beats={position}")
    return position


def note_values(
    timestamps: Sequence[int], bpm: float, denominators: tuple[int, ...], offset_ms: float = 0,
    *, debug_log: list[str] | None = None,
) -> list[Fraction]:
    """Quantize onset positions within each beat, then difference them.

    Offset is the analysis start relative to the file, in milliseconds. Onsets
    before it are ignored. Each retained onset is measured from the offset;
    its complete beats are kept and its remainder is matched to an allowed
    fraction in [0, 1]. A remainder rounded to 1 reaches the next full beat.
    Consecutive quantized positions determine note durations.
    The first retained onset must quantize to zero.
    Onsets at the same quantized position produce a zero duration.

    If supplied, debug_log receives inputs, quantized positions, and results.
    Times are microseconds.
    """
    import math

    def log(message: str) -> None:
        if debug_log is not None:
            debug_log.append(message)

    log(f"note_values inputs: timestamps_us={list(timestamps)!r}, bpm={bpm!r}, "
        f"denominators={denominators!r}, offset_ms={offset_ms!r}")
    values = possible_note_values(bpm, denominators)
    log(f"possible_note_values={values!r}")
    if not math.isfinite(offset_ms) or offset_ms < 0:
        raise ValueError("Offset must be a non-negative finite number.")
    anchor = offset_ms * 1_000
    onsets = [t for t in timestamps if anchor <= t]
    beat_us = 60_000_000 / bpm
    log(f"retained_onsets_us={onsets!r}, anchor_us={anchor}, beat_us={beat_us!r}")
    fractions = [Fraction(0), *[value for value in values if value <= 1]]
    log(f"fractions={fractions!r}")
    result = []
    for index, onset in enumerate(onsets):
        position = _resolve_duration(
            onset, anchor, beat_us, fractions, index=index, log=log,
        )
        if index == 0 and position != 0:
            log(f"ERROR: First onset duration must round to zero. position_beats={position}")
            raise ValueError("First onset duration must round to zero.")
        result.append(position)
    log(f"positions_beats={result!r}")
    notes = []
    for previous, current in zip(result, result[1:]):
        fraction = current - previous
        notes.append(fraction)
        log(f"note_value={notes[-1]!r}, position_beats={current}")
    log(f"note_values result={notes!r}")
    return notes
