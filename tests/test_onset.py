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
                librosa.onset.onset_detect.return_value = [0.01]
                with patch.dict("sys.modules", {"librosa": librosa}):
                    result = OnsetDetector().detect("audio.wav", milliseconds)
                librosa.load.assert_called_once_with("audio.wav", sr=None, mono=True)
                for method in (librosa.onset.onset_strength, librosa.onset.onset_detect):
                    self.assertEqual(method.call_args.kwargs["hop_length"], expected)
                    self.assertEqual(method.call_args.kwargs["sr"], 44_100)
                self.assertEqual(result.timestamps, (10_000,))
                self.assertEqual(result.duration, 0.01)

    def test_invalid_hop_length(self):
        for milliseconds in (0, -1, float("nan"), float("inf"), float("-inf")):
            with self.subTest(milliseconds=milliseconds), self.assertRaises(ValueError):
                OnsetDetector().detect("audio.wav", milliseconds)
