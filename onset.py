"""Audio onset detection, independent of the desktop interface."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Analysis:
    """Onset timestamps in integer microseconds and audio duration in seconds."""

    timestamps: tuple[int, ...]
    duration: float


class OnsetDetector:
    """Load audio and detect the timestamps of sound onsets using librosa."""

    def detect(self, path: str) -> Analysis:
        # Loading librosa and its first analysis can take time, so defer the import.
        import librosa

        audio, sample_rate = librosa.load(path, sr=None, mono=True)
        if not len(audio):
            raise ValueError("The selected file contains no audio samples.")

        # Advance by 10 ms, rounded down to whole samples (at least one).
        hop_length = max(1, sample_rate // 100)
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
