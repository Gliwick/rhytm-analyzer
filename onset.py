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

    def detect(self, path: str, hop_length_ms: float = 10) -> Analysis:
        if not math.isfinite(hop_length_ms) or hop_length_ms <= 0:
            raise ValueError("Hop length must be a positive finite number of milliseconds.")
        # Loading librosa and its first analysis can take time, so defer the import.
        import librosa

        audio, sample_rate = librosa.load(path, sr=None, mono=True)
        if not len(audio):
            raise ValueError("The selected file contains no audio samples.")

        # Round down to whole samples, with a minimum of one sample.
        hop_length = max(1, math.floor(sample_rate * hop_length_ms / 1_000))
        envelope = librosa.onset.onset_strength(
            y=audio, sr=sample_rate, hop_length=hop_length
        )
        timestamps = librosa.onset.onset_detect(
            onset_envelope=envelope,
            sr=sample_rate,
            hop_length=hop_length,
            units="time",
        )
        return Analysis(
            timestamps=tuple(round(timestamp * 1_000_000) for timestamp in timestamps),
            duration=len(audio) / sample_rate,
        )
