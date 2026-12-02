"""Audio onset detection, independent of the desktop interface."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Analysis:
    """Onset timestamps in integer microseconds and audio duration in seconds."""

    timestamps: tuple[int, ...]
    duration: float


class OnsetDetector:
    """Load audio and detect the timestamps of sound onsets using librosa."""

    @staticmethod
    def convert_advanced_options(
        sample_rate: int, hop_length: int, options: dict[str, float | None]
    ) -> dict[str, float | int]:
        """Convert peak-picking durations from milliseconds to envelope frames."""
        peak_options = {}
        for name, value in options.items():
            if name not in {"pre_max", "post_max", "pre_avg", "post_avg", "wait", "delta"}:
                raise ValueError(f"Unknown onset option: {name}")
            if value is None:
                continue
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be a non-negative finite number.")
            if name == "delta":
                peak_options[name] = value
            else:
                frames = math.floor(value * sample_rate / (1_000 * hop_length))
                peak_options[name] = frames + (1 if name in {"post_max", "post_avg"} else 0)
        return peak_options

    def detect(self, path: str, hop_length_ms: float | None = None, *,
               offset_ms: float = 0, **options: float | None) -> Analysis:
        if hop_length_ms is not None and (not math.isfinite(hop_length_ms) or hop_length_ms <= 0):
            raise ValueError("Hop length must be a positive finite number of milliseconds.")
        if not math.isfinite(offset_ms) or offset_ms < 0:
            raise ValueError("Offset must be a non-negative finite number of milliseconds.")
        # Loading librosa and its first analysis can take time, so defer the import.
        import librosa

        audio, sample_rate = librosa.load(path, sr=None, mono=True)
        if not len(audio):
            raise ValueError("The selected file contains no audio samples.")

        # Round down to whole samples, with a minimum of one sample.
        hop_length = (512 if hop_length_ms is None else
                      max(1, math.floor(sample_rate * hop_length_ms / 1_000)))
        peak_options = self.convert_advanced_options(sample_rate, hop_length, options)
        envelope = librosa.onset.onset_strength(
            y=audio, sr=sample_rate, hop_length=hop_length
        )
        start_frame = math.floor(offset_ms * sample_rate / (1_000 * hop_length))
        if start_frame >= len(envelope):
            raise ValueError("Offset is beyond the available onset frames.")
        timestamps = librosa.onset.onset_detect(
            onset_envelope=envelope[start_frame:],
            sr=sample_rate,
            hop_length=hop_length,
            units="time",
            **peak_options,
        )
        start_time = start_frame * hop_length / sample_rate
        return Analysis(
            timestamps=tuple(round((timestamp + start_time) * 1_000_000)
                             for timestamp in timestamps),
            duration=len(audio) / sample_rate,
        )
