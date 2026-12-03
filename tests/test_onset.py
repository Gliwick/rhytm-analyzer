"""Tests for configurable onset timing resolution."""

import unittest
from unittest.mock import Mock, patch

from onset import OnsetDetector


class OnsetDetectorTests(unittest.TestCase):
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
        for offset in (-1, float("nan"), float("inf")):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                OnsetDetector().detect("audio.wav", offset_ms=offset)

    def test_invalid_hop_length(self):
        for milliseconds in (0, -1, float("nan"), float("inf"), float("-inf")):
            with self.subTest(milliseconds=milliseconds), self.assertRaises(ValueError):
                OnsetDetector().detect("audio.wav", milliseconds)

    def test_optional_peak_settings_and_default_hop(self):
        librosa = Mock()
        librosa.load.return_value = ([0] * 441, 44_100)
        librosa.onset.onset_strength.return_value = [1, 2]
        librosa.onset.onset_detect.return_value = []
        with patch.dict("sys.modules", {"librosa": librosa}):
            OnsetDetector().detect("audio.wav", pre_max=30, post_max=0,
                                   pre_avg=None, post_avg=100, wait=15, delta=0.2)
        kwargs = librosa.onset.onset_detect.call_args.kwargs
        self.assertEqual(kwargs["hop_length"], 512)
        self.assertEqual({key: kwargs[key] for key in ("pre_max", "post_max", "post_avg", "wait", "delta")},
                         {"pre_max": 2, "post_max": 1, "post_avg": 9, "wait": 1, "delta": 0.2})
        self.assertNotIn("pre_avg", kwargs)

    def test_invalid_peak_settings(self):
        for name, value in (("wait", -1), ("delta", float("nan")), ("pre_max", float("inf"))):
            with self.subTest(name=name), self.assertRaises(ValueError):
                OnsetDetector.convert_advanced_options(44_100, 441, {name: value})

    def test_convert_advanced_options(self):
        convert = OnsetDetector.convert_advanced_options
        self.assertEqual(convert(44_100, 441, {
            "pre_max": 29, "post_max": 0, "pre_avg": 20,
            "post_avg": 20, "wait": 0, "delta": 0.07,
        }), {"pre_max": 2, "post_max": 1, "pre_avg": 2,
             "post_avg": 3, "wait": 0, "delta": 0.07})
        self.assertEqual(convert(48_000, 240, {"wait": 12.5, "delta": None}), {"wait": 2})
        self.assertEqual(convert(44_100, 512, {"pre_max": None}), {})
        with self.assertRaises(ValueError):
            convert(44_100, 441, {"unknown": None})
