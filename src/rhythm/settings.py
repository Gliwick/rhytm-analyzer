"""Settings parsing and timing calculations, independent of Tkinter."""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class FrameTiming:
    """Nominal hop duration and exact note limits in hop frames."""

    hop_ms: float
    min_note_frames: int
    default_frames: int


@dataclass(frozen=True)
class AnalysisSettings:
    """Validated settings captured for a single analysis and note conversion."""

    bpm: float
    denominators: tuple[int, ...]
    offset_ms: float
    hop_length_ms: float
    advanced_options: tuple[tuple[str, float | int], ...]

    def detector_kwargs(self) -> dict[str, float | int]:
        return {"hop_length_ms": self.hop_length_ms,
                "offset_ms": self.offset_ms, **dict(self.advanced_options)}


def hop_length_ms(numerator: str, denominator: str, bpm: float,
                  denominators: tuple[int, ...]) -> float:
    """Validate a fraction of a beat and convert it to milliseconds."""
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError("BPM must be a positive finite number.")
    if not denominators or any(d <= 0 for d in denominators):
        raise ValueError("Select at least one positive denominator.")
    if not numerator.strip() or not denominator.strip():
        raise ValueError("Hop length is required; enter both a numerator and denominator.")
    try:
        n, d = int(numerator), int(denominator)
        if n <= 0 or d <= 0:
            raise ValueError
        value = Fraction(n, d)
    except ValueError:
        raise ValueError("Hop length must have a positive integer numerator and denominator.") from None
    default = Fraction(1, math.lcm(*denominators))
    if (default / value).denominator != 1:
        raise ValueError(
            f"Maximum allowed hop length: {default.numerator}/{default.denominator} beats "
            f"({float(default) * (60_000 / bpm):g} ms). "
            "The default hop length must be a multiple of the entered hop length."
        )
    result = float(value) * (60_000 / bpm)
    if not math.isfinite(result) or result <= 0:
        raise ValueError("Hop length is too small or too large to represent.")
    return result


def parse_bpm(raw: str) -> float:
    try:
        bpm = float(raw)
    except ValueError:
        raise ValueError("BPM must be a positive finite number.") from None
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError("BPM must be a positive finite number.")
    return bpm


def parse_offset(raw: str) -> float:
    message = "Offset must be a non-negative finite number of milliseconds."
    try:
        offset = float(raw)
    except ValueError:
        raise ValueError(message) from None
    if not math.isfinite(offset) or offset < 0:
        raise ValueError(message)
    return offset


def default_hop(denominators: tuple[int, ...]) -> tuple[str, str]:
    return ("1", str(math.lcm(*denominators))) if denominators else ("", "")


def frame_timing(numerator: str, denominator: str, bpm: float,
                 denominators: tuple[int, ...]) -> FrameTiming:
    hop_ms = hop_length_ms(numerator, denominator, bpm, denominators)
    hop_beats = Fraction(int(numerator), int(denominator))
    # Exact beat fractions avoid rounding an integral frame count down by one.
    min_note_frames = int(Fraction(1, max(denominators)) / hop_beats)
    return FrameTiming(hop_ms, min_note_frames,
                       min(round(30 / hop_ms), min_note_frames - 1))


def parse_advanced_options(raw_fields: Mapping[str, str], enabled: bool,
                           timing: FrameTiming) -> dict[str, float | int]:
    options: dict[str, float | int] = {
        "pre_max": timing.default_frames, "wait": timing.default_frames}
    if enabled:
        for name, raw in raw_fields.items():
            raw = raw.strip()
            if not raw:
                continue
            try:
                value = float(raw) if name == "delta" else int(raw)
            except ValueError:
                if name != "delta":
                    raise ValueError("Time windows and wait must be integer hop frames.") from None
                raise ValueError("Delta must be a number.") from None
            if not math.isfinite(value) or value < 0:
                raise ValueError("Advanced values must be finite and non-negative.")
            if name in {"post_max", "post_avg"} and value == 0:
                raise ValueError(f"{name.replace('_', ' ').capitalize()} must be positive.")
            if name in {"pre_max", "post_max", "wait"} and value >= timing.min_note_frames:
                raise ValueError(f"{name.replace('_', ' ').capitalize()} must be less than "
                                 f"{timing.min_note_frames} hop frames (the minimum note duration). "
                                 f"Maximum allowed: {timing.min_note_frames - 1} hop frames "
                                 f"({(timing.min_note_frames - 1) * timing.hop_ms:g} ms).")
            options[name] = value
    return options


def frame_preview(name: str, raw: str, timing: FrameTiming | None) -> str:
    """Show nominal frame duration; approximate implicit librosa defaults."""
    if timing is None:
        return "— ms"
    prefix = ""
    try:
        if raw.strip():
            frames = int(raw)
            if frames < 0 or (name.startswith("post") and frames == 0):
                raise ValueError
        elif name in {"pre_max", "wait"}:
            frames = timing.default_frames
        else:
            frames = 1 if name == "post_max" else math.floor(100 / timing.hop_ms)
            if name == "post_avg":
                frames += 1
            prefix = "≈ "
        return f"{prefix}{frames * timing.hop_ms:.3f} ms"
    except ValueError:
        return "— ms"


def parse_settings(bpm: str, offset: str, denominators: tuple[int, ...],
                   hop_numerator: str, hop_denominator: str,
                   advanced_enabled: bool, advanced_fields: Mapping[str, str]) -> AnalysisSettings:
    tempo = parse_bpm(bpm)
    timing = frame_timing(hop_numerator, hop_denominator, tempo, denominators)
    options = parse_advanced_options(advanced_fields, advanced_enabled, timing)
    return AnalysisSettings(tempo, denominators, parse_offset(offset), timing.hop_ms,
                            tuple(options.items()))
