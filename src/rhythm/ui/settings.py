"""Collect UI form inputs into a validated snapshot for one analysis."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from rhythm.ui.fields import ADVANCED_FIELDS, BPM, HOP, OFFSET, FrameTiming, advanced_field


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
    return HOP.validate(HOP.parse((numerator, denominator)), bpm, denominators)


def parse_bpm(raw: str) -> float:
    return cast(float, BPM.parse(raw))


def parse_offset(raw: str) -> float:
    return cast(float, OFFSET.parse(raw))


def default_hop(denominators: tuple[int, ...]) -> tuple[str, str]:
    return HOP.default(denominators)


def frame_timing(numerator: str, denominator: str, bpm: float,
                 denominators: tuple[int, ...]) -> FrameTiming:
    return HOP.timing((numerator, denominator), bpm, denominators)


def parse_advanced_options(raw_fields: Mapping[str, str], enabled: bool,
                           timing: FrameTiming) -> dict[str, float | int]:
    # Reject unknown keys even when their values would otherwise be ignored.
    for name in raw_fields:
        advanced_field(name)
    options = {}
    for name, definition in ADVANCED_FIELDS.items():
        value = definition.parse(raw_fields.get(name, "") if enabled else "", timing)
        if value is not None:
            options[name] = value
    return options


def frame_preview(name: str, raw: str, timing: FrameTiming | None) -> str:
    """Show a duration, an implicit default, or the full validation error."""
    try:
        return advanced_field(name).preview(raw, timing)
    except ValueError as error:
        return str(error)


def parse_settings(bpm: str, offset: str, denominators: tuple[int, ...],
                   hop_numerator: str, hop_denominator: str,
                   advanced_enabled: bool, advanced_fields: Mapping[str, str]) -> AnalysisSettings:
    tempo = parse_bpm(bpm)
    timing = frame_timing(hop_numerator, hop_denominator, tempo, denominators)
    options = parse_advanced_options(advanced_fields, advanced_enabled, timing)
    return AnalysisSettings(tempo, denominators, parse_offset(offset), timing.hop_ms,
                            tuple(options.items()))
