"""Tests for advanced onset settings without a graphical display."""

import unittest
from dataclasses import FrozenInstanceError

from rhythm.ui.settings import (
    default_hop, frame_preview, frame_timing, hop_length_ms, parse_advanced_options,
    parse_bpm, parse_offset, parse_settings,
)


class AdvancedOptionsTests(unittest.TestCase):
    def test_hop_length_uses_lcm_and_exact_divisibility(self):
        self.assertAlmostEqual(hop_length_ms("1", "24", 120, (3, 8)), 500 / 24)
        self.assertAlmostEqual(hop_length_ms("1", "48", 120, (3, 8)), 500 / 48)
        for numerator, denominator in (("1", "8"), ("2", "24"), ("0", "24"), ("1", "0"), ("x", "24")):
            with self.subTest(numerator=numerator, denominator=denominator), self.assertRaises(ValueError):
                hop_length_ms(numerator, denominator, 120, (3, 8))

    def test_hop_length_requires_both_parts(self):
        for numerator, denominator in (("", "24"), ("1", ""), (" ", " ")):
            with self.subTest(numerator=numerator, denominator=denominator):
                with self.assertRaisesRegex(ValueError, "Hop length is required"):
                    hop_length_ms(numerator, denominator, 120, (3, 8))

    def test_invalid_hop_length_shows_maximum_and_divisibility_rule(self):
        for denominator in ("8", "25"):
            with self.subTest(denominator=denominator):
                with self.assertRaisesRegex(ValueError, r"Maximum allowed hop length: 1/24 beats \(20\.8333 ms\).*must be a multiple"):
                    hop_length_ms("1", denominator, 120, (3, 8))

    def timing(self, bpm=120, denominator="80"):
        return frame_timing("1", denominator, bpm, (8,))

    def test_frame_defaults(self):
        timing = self.timing()
        self.assertEqual(timing.min_note_frames, 10)
        self.assertEqual(parse_advanced_options({}, True, timing), {"pre_max": 5, "wait": 5})
        self.assertEqual(parse_advanced_options({"wait": "invalid"}, False, timing),
                         {"pre_max": 5, "wait": 5})
        self.assertEqual(parse_advanced_options({}, True, self.timing(600)),
                         {"pre_max": 9, "wait": 9})
        self.assertEqual(parse_advanced_options({}, True, self.timing(600, "8")),
                         {"pre_max": 0, "wait": 0})

    def test_peak_limits_are_strict_in_frames(self):
        for name in ("pre_max", "post_max", "wait"):
            for value in ("10", "11"):
                with self.subTest(name=name, value=value), self.assertRaisesRegex(
                    ValueError, r"less than 10 hop frames.*Maximum allowed: 9 hop frames \(56\.25 ms\)"
                ):
                    parse_advanced_options({name: value}, True, self.timing())
            self.assertEqual(parse_advanced_options({name: "9"}, True, self.timing())[name], 9)

    def test_frame_fields_require_integers_and_librosa_ranges(self):
        for name in ("pre_max", "post_max", "pre_avg", "post_avg", "wait"):
            for value in ("1.5", "1.0", "nan", "inf", "invalid", "-1"):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    parse_advanced_options({name: value}, True, self.timing())
            if name.startswith("post"):
                with self.assertRaisesRegex(ValueError, "positive"):
                    parse_advanced_options({name: "0"}, True, self.timing())
            else:
                self.assertEqual(parse_advanced_options({name: "0"}, True, self.timing())[name], 0)
        for name in ("pre_avg", "post_avg"):
            self.assertEqual(parse_advanced_options({name: "20"}, True, self.timing())[name], 20)
        self.assertEqual(parse_advanced_options({"delta": "0.2"}, True, self.timing())["delta"], 0.2)
        for value in ("invalid", "nan", "inf", "-0.1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_advanced_options({"delta": value}, True, self.timing())

    def test_previews_show_defaults_and_edits(self):
        for name, expected in (("pre_max", "31.250 ms"), ("wait", "31.250 ms"),
                               ("post_max", "librosa default"), ("pre_avg", "librosa default"),
                               ("post_avg", "librosa default")):
            self.assertEqual(frame_preview(name, "", self.timing()), expected)
        for name in ("post_max", "pre_avg", "post_avg"):
            self.assertEqual(frame_preview(name, " ", None), "librosa default")
            self.assertEqual(frame_preview(name, "2", self.timing()), "12.500 ms")
        self.assertEqual(parse_advanced_options(
            {name: "" for name in ("post_max", "pre_avg", "post_avg")}, True, self.timing()),
            {"pre_max": 5, "wait": 5})
        self.assertEqual(frame_preview("pre_max", "2", self.timing()), "12.500 ms")
        self.assertEqual(frame_preview("pre_max", "2", self.timing(60)), "25.000 ms")
        self.assertEqual(frame_preview("wait", "2", self.timing(60)), "25.000 ms")
        for raw in ("1.5", "-1", "invalid"):
            with self.assertRaises(ValueError) as invalid:
                parse_advanced_options({"wait": raw}, True, self.timing())
            self.assertEqual(frame_preview("wait", raw, self.timing()), str(invalid.exception))
        self.assertEqual(frame_preview("post_avg", "0", self.timing()), "Post avg must be positive.")
        self.assertEqual(frame_preview("wait", "2", None), "— ms")

    def test_preview_enforces_timing_limits_and_validates_without_timing(self):
        with self.assertRaises(ValueError) as invalid:
            parse_advanced_options({"wait": "10"}, True, self.timing())
        self.assertEqual(frame_preview("wait", "10", self.timing()), str(invalid.exception))
        self.assertEqual(frame_preview("wait", "invalid", None),
                         "Wait must be an integer number of hop frames.")

    def test_unknown_advanced_options_are_rejected_even_when_disabled(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled), self.assertRaisesRegex(ValueError, "Unknown onset option"):
                parse_advanced_options({"unknown": ""}, enabled, self.timing())

    def test_bpm_and_offset_validation(self):
        for value in ("", "invalid", "0", "nan", "inf", "-1"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "BPM must"):
                parse_bpm(value)
        for value in ("", "invalid", "nan", "inf", "-1"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "Offset must"):
                parse_offset(value)
        self.assertEqual(parse_bpm("120"), 120)
        self.assertEqual(parse_offset("0"), 0)
        self.assertEqual(parse_offset("1.25"), 1.25)

    def test_denominators_and_exact_frame_calculations(self):
        for denominators in ((), (0,), (-1,)):
            with self.subTest(denominators=denominators), self.assertRaises(ValueError):
                hop_length_ms("1", "24", 120, denominators)
        self.assertEqual(default_hop((3, 8)), ("1", "24"))
        self.assertEqual(default_hop(()), ("", ""))
        self.assertEqual(frame_timing("1", "100", 123, (5,)).min_note_frames, 20)

    def test_settings_snapshot_is_immutable_and_detector_kwargs_are_independent(self):
        raw = {"delta": "0.2"}
        settings = parse_settings("120", "100", (8,), "1", "80", True, raw)
        raw["delta"] = "0.9"
        expected = {"hop_length_ms": 6.25, "offset_ms": 100, "pre_max": 5, "wait": 5, "delta": 0.2}
        self.assertEqual(settings.detector_kwargs(), expected)
        settings.detector_kwargs()["delta"] = 0.5
        self.assertEqual(settings.detector_kwargs(), expected)
        with self.assertRaises(FrozenInstanceError):
            settings.bpm = 60
