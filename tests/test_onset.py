"""Tests for configurable onset timing resolution."""

import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from rhythm.onset import OnsetDetector


class OnsetDetectorTests(unittest.TestCase):
    def test_detector_can_be_used_without_importing_the_ui(self):
        result = subprocess.run(
            [sys.executable, "-c", """
import sys
from rhythm.onset import OnsetDetector
assert OnsetDetector.validate_advanced_options({'wait': 12}) == {'wait': 12}
assert not any(name == 'rhythm.ui' or name.startswith(('rhythm.ui.', 'tkinter'))
               for name in sys.modules)
"""], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hop_uses_native_rate_and_rounds_down_to_samples(self):
        for milliseconds, expected in ((10, 441), (7.5, 330), (0.001, 1)):
            with self.subTest(milliseconds=milliseconds):
                librosa = Mock()
                librosa.load.return_value = ([0] * 441, 44_100)
                librosa.onset.onset_strength.return_value = [1, 2]
                librosa.onset.onset_detect.return_value = [0.01]
                with patch.dict("sys.modules", {"librosa": librosa}):
                    result = OnsetDetector().detect("audio.wav", milliseconds)
                librosa.load.assert_called_once_with("audio.wav", sr=None, mono=True)
                for method in (librosa.onset.onset_strength, librosa.onset.onset_detect):
                    self.assertEqual(method.call_args.kwargs["hop_length"], expected)
                    self.assertEqual(method.call_args.kwargs["sr"], 44_100)
                self.assertEqual(result.timestamps, (10_000,))
                self.assertEqual(result.duration, 0.01)

    def test_offset_slices_envelope_and_restores_file_timestamps(self):
        librosa = Mock()
        librosa.load.return_value = ([0] * 1000, 1000)
        librosa.onset.onset_strength.return_value = list(range(10))
        librosa.onset.onset_detect.return_value = [0, 0.2]
        with patch.dict("sys.modules", {"librosa": librosa}):
            result = OnsetDetector().detect("audio.wav", 100, offset_ms=250)
        self.assertEqual(librosa.onset.onset_detect.call_args.kwargs["onset_envelope"], list(range(2, 10)))
        self.assertEqual(result.timestamps, (200_000, 400_000))
        self.assertEqual(result.duration, 1)

    def test_offset_after_envelope_raises_error(self):
        librosa = Mock()
        librosa.load.return_value = ([0] * 100, 1000)
        librosa.onset.onset_strength.return_value = [1, 2]
        with patch.dict("sys.modules", {"librosa": librosa}):
            with self.assertRaisesRegex(ValueError, "Offset is beyond the available onset frames"):
                OnsetDetector().detect("audio.wav", 100, offset_ms=200)
        librosa.onset.onset_detect.assert_not_called()

    def test_invalid_offset(self):
        for offset in (-1, float("nan"), float("inf"), True):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                OnsetDetector().detect("audio.wav", offset_ms=offset)

    def test_invalid_hop_length(self):
        for milliseconds in (0, -1, float("nan"), float("inf"), float("-inf"), True):
            with self.subTest(milliseconds=milliseconds), self.assertRaises(ValueError):
                OnsetDetector().detect("audio.wav", milliseconds)

    def test_empty_audio_raises_a_detector_error(self):
        librosa = Mock()
        librosa.load.return_value = ([], 44_100)
        with patch.dict("sys.modules", {"librosa": librosa}):
            with self.assertRaisesRegex(ValueError, "no audio samples"):
                OnsetDetector().detect("audio.wav")
        librosa.onset.onset_detect.assert_not_called()

    def test_optional_peak_settings_and_default_hop(self):
        librosa = Mock()
        librosa.load.return_value = ([0] * 441, 44_100)
        librosa.onset.onset_strength.return_value = [1, 2]
        librosa.onset.onset_detect.return_value = []
        with patch.dict("sys.modules", {"librosa": librosa}):
            OnsetDetector().detect("audio.wav", pre_max=30, post_max=1,
                                   pre_avg=None, post_avg=100, wait=15, delta=0.2)
        kwargs = librosa.onset.onset_detect.call_args.kwargs
        self.assertEqual(kwargs["hop_length"], 512)
        self.assertEqual({key: kwargs[key] for key in ("pre_max", "post_max", "post_avg", "wait", "delta")},
                         {"pre_max": 30, "post_max": 1, "post_avg": 100, "wait": 15, "delta": 0.2})
        self.assertNotIn("pre_avg", kwargs)

    def test_invalid_peak_settings(self):
        for name, value in (("wait", -1), ("delta", float("nan")),
                            ("pre_max", float("inf")), ("wait", 1.5),
                            ("pre_avg", 2.0), ("post_max", 0),
                            ("post_avg", 0), ("wait", True), ("delta", True)):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                OnsetDetector.validate_advanced_options({name: value})

    def test_validate_advanced_options_preserves_native_frames(self):
        validate = OnsetDetector.validate_advanced_options
        options = {"pre_max": 0, "post_max": 1, "pre_avg": 20,
                   "post_avg": 20, "wait": 0, "delta": 0.07}
        self.assertEqual(validate(options), options)
        self.assertEqual(validate({"wait": 12, "delta": None}), {"wait": 12})
        self.assertEqual(validate({"pre_max": None}), {})
        with self.assertRaises(ValueError):
            validate({"unknown": None})
