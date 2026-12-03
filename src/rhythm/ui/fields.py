"""UI field definitions for parsing form values, defaults, and previews."""

import math
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType


@dataclass(frozen=True)
class FrameTiming:
    """Nominal hop duration and exact note limits in hop frames."""

    hop_ms: float
    min_note_frames: int
    default_frames: int


@dataclass(frozen=True)
class NumericField:
    """A finite number with configurable bounds and blank-input behavior."""

    name: str
    label: str
    unit: str = ""
    minimum: float = 0
    inclusive: bool = True
    required: bool = True
    error_message: str = ""
    initial: str = ""

    @property
    def display_label(self) -> str:
        return f"{self.label} ({self.unit})" if self.unit else self.label

    @property
    def has_preview(self) -> bool:
        return False

    @property
    def invalid_message(self) -> str:
        if self.error_message:
            return self.error_message
        bound = f"at least {self.minimum:g}" if self.inclusive else f"greater than {self.minimum:g}"
        return f"{self.label} must be a finite number {bound}."

    def default(self, timing: FrameTiming | None = None) -> float | int | None:
        return None

    def convert(self, raw: str) -> float | int:
        return float(raw)

    def within_bounds(self, value: float | int) -> bool:
        return value >= self.minimum if self.inclusive else value > self.minimum

    def parse(self, raw: str, timing: FrameTiming | None = None) -> float | int | None:
        raw = raw.strip()
        if not raw and not self.required:
            value = self.default(timing)
            return self.validate(value, timing) if value is not None else None
        try:
            value = self.convert(raw)
        except (ValueError, OverflowError):
            raise ValueError(self.invalid_message) from None
        return self.validate(value, timing)

    def validate(self, value: float | int, timing: FrameTiming | None = None) -> float | int:
        try:
            valid = (isinstance(value, (int, float)) and not isinstance(value, bool)
                     and math.isfinite(value)
                     and self.within_bounds(value))
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError(self.invalid_message)
        return value

    def preview(self, raw: str, timing: FrameTiming | None = None) -> str:
        self.parse(raw, timing)
        return ""


@dataclass(frozen=True)
class FrameField(NumericField):
    """An integer window with optional musical limits and duration feedback."""

    unit: str = "frames"
    required: bool = False
    timing_default: bool = False
    limit_to_note: bool = False

    @property
    def has_preview(self) -> bool:
        return True

    @property
    def invalid_message(self) -> str:
        return self.error_message or f"{self.label} must be an integer number of hop frames."

    def convert(self, raw: str) -> int:
        return int(raw)

    def default(self, timing: FrameTiming | None = None) -> int | None:
        return timing.default_frames if self.timing_default and timing is not None else None

    def validate(self, value: float | int, timing: FrameTiming | None = None) -> int:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(self.invalid_message)
        if not self.within_bounds(value):
            if (self.minimum == 1 and self.inclusive) or (self.minimum == 0 and not self.inclusive):
                raise ValueError(f"{self.label} must be positive.")
            if self.minimum == 0 and self.inclusive:
                raise ValueError(f"{self.label} must be non-negative.")
            raise ValueError(super().invalid_message)
        if self.limit_to_note and timing is not None and value >= timing.min_note_frames:
            maximum = timing.min_note_frames - 1
            raise ValueError(
                f"{self.label} must be less than {timing.min_note_frames} hop frames "
                f"(the minimum note duration). Maximum allowed: {maximum} hop frames "
                f"({maximum * timing.hop_ms:g} ms)."
            )
        return value

    def preview(self, raw: str, timing: FrameTiming | None = None) -> str:
        value = self.parse(raw, timing)
        if value is None and not self.timing_default:
            return "librosa default"
        if timing is None or value is None:
            return "— ms"
        try:
            milliseconds = value * timing.hop_ms
        except OverflowError:
            raise ValueError(f"{self.label} is too large to represent in milliseconds.") from None
        if not math.isfinite(milliseconds):
            raise ValueError(f"{self.label} is too large to represent in milliseconds.")
        return f"{milliseconds:.3f} ms"


@dataclass(frozen=True)
class DenominatorField:
    """Available subdivisions and the initial selection."""

    label: str = "Denominators"
    choices: tuple[int, ...] = (2, 3, 4, 5, 6, 8, 12, 16)
    initial: tuple[int, ...] = (12,)

    def validate(self, values: tuple[int, ...]) -> tuple[int, ...]:
        if not values or any(not isinstance(d, int) or isinstance(d, bool) or d <= 0 for d in values):
            raise ValueError("Select at least one positive denominator.")
        return values


@dataclass(frozen=True)
class BeatFractionField:
    """An exact beat fraction with optional subdivision constraints."""

    name: str
    label: str
    unit: str = "beats"
    require_default_multiple: bool = False

    @property
    def display_label(self) -> str:
        return f"{self.label} ({self.unit})"

    @property
    def has_preview(self) -> bool:
        return True

    def default(self, denominators: tuple[int, ...]) -> tuple[str, str]:
        return ("1", str(math.lcm(*denominators))) if denominators else ("", "")

    def parse(self, raw: tuple[str, str]) -> Fraction:
        numerator, denominator = raw
        if not numerator.strip() or not denominator.strip():
            raise ValueError(f"{self.label} is required; enter both a numerator and denominator.")
        try:
            n, d = int(numerator), int(denominator)
            if n <= 0 or d <= 0:
                raise ValueError
            return Fraction(n, d)
        except ValueError:
            raise ValueError(f"{self.label} must have a positive integer numerator and denominator.") from None

    def validate(self, value: Fraction, bpm: float, denominators: tuple[int, ...]) -> float:
        BPM.validate(bpm)
        DENOMINATORS.validate(denominators)
        if value <= 0:
            raise ValueError(f"{self.label} must have a positive integer numerator and denominator.")
        if self.require_default_multiple:
            default = Fraction(1, math.lcm(*denominators))
            if (default / value).denominator != 1:
                raise ValueError(
                    f"Maximum allowed {self.label.lower()}: {default.numerator}/{default.denominator} beats "
                    f"({float(default) * (60_000 / bpm):g} ms). "
                    f"The default {self.label.lower()} must be a multiple of the entered {self.label.lower()}."
                )
        try:
            result = float(value) * (60_000 / bpm)
        except OverflowError:
            result = math.inf
        if not math.isfinite(result) or result <= 0:
            raise ValueError(f"{self.label} is too small or too large to represent.")
        return result

    def timing(self, raw: tuple[str, str], bpm: float, denominators: tuple[int, ...]) -> FrameTiming:
        value = self.parse(raw)
        hop_ms = self.validate(value, bpm, denominators)
        # Exact beat fractions avoid rounding an integral frame count down by one.
        minimum = int(Fraction(1, max(denominators)) / value)
        maximum = minimum - 1
        nearest = 30 / hop_ms
        default = maximum if nearest >= maximum else round(nearest)
        return FrameTiming(hop_ms, minimum, default)

    def preview(self, raw: tuple[str, str], bpm: float | None,
                denominators: tuple[int, ...] | None) -> str:
        # Do not repeat an upstream error when it also left the default hop empty.
        if denominators is None and not any(part.strip() for part in raw):
            return "— ms"
        value = self.parse(raw)
        if bpm is None or denominators is None:
            return "— ms"
        return f"{self.validate(value, bpm, denominators):.3f} ms"


BPM = NumericField("bpm", "BPM", inclusive=False,
                   error_message="BPM must be a positive finite number.", initial="120")
OFFSET = NumericField("offset_ms", "Offset", unit="ms",
                      error_message="Offset must be a non-negative finite number of milliseconds.", initial="0")
HOP = BeatFractionField("hop", "Hop length", require_default_multiple=True)
DENOMINATORS = DenominatorField()

ADVANCED_FIELDS = MappingProxyType({field.name: field for field in (
    FrameField("pre_max", "Pre max", timing_default=True, limit_to_note=True),
    FrameField("post_max", "Post max", minimum=1, limit_to_note=True),
    FrameField("pre_avg", "Pre avg"),
    FrameField("post_avg", "Post avg", minimum=1),
    NumericField("delta", "Delta", required=False,
                 error_message="Delta must be a non-negative finite number."),
    FrameField("wait", "Wait", timing_default=True, limit_to_note=True),
)})


def advanced_field(name: str) -> NumericField:
    try:
        return ADVANCED_FIELDS[name]
    except KeyError:
        raise ValueError(f"Unknown onset option: {name}") from None
