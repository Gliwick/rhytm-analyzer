"""Tests for reusable UI field definitions and form validation."""

import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction

from rhythm.ui.fields import (
    ADVANCED_FIELDS, BPM, DENOMINATORS, HOP, BeatFractionField, FrameField, NumericField,
)
from rhythm.ui.settings import frame_timing, parse_advanced_options


class FieldDefinitionTests(unittest.TestCase):
    def test_numeric_configuration_controls_bounds_requiredness_and_labels(self):
        field = NumericField("gain", "Gain", unit="dB", minimum=2)
        self.assertEqual(field.display_label, "Gain (dB)")
        self.assertEqual(field.parse(" 2 "), 2)
        for raw in ("", "1", "nan", "inf", "invalid"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                field.parse(raw)
        exclusive = NumericField("gain", "Gain", minimum=2, inclusive=False, required=False)
        self.assertIsNone(exclusive.parse(" "))
        with self.assertRaises(ValueError):
            exclusive.parse("2")
        self.assertEqual(exclusive.parse("2.5"), 2.5)

    def test_frame_configuration_works_for_a_new_name(self):
        field = FrameField("custom", "Custom", minimum=1, limit_to_note=True)
        timing = frame_timing("1", "80", 120, (8,))
        self.assertEqual(field.parse("9", timing), 9)
        self.assertEqual(field.preview("2", timing), "12.500 ms")
        self.assertEqual(field.preview("", timing), "librosa default")
        for value in (0, 10, 1.0, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                field.validate(value, timing)
        # Without musical context, only the numeric rules apply.
        self.assertEqual(field.validate(100), 100)
        exclusive = FrameField("custom", "Custom", inclusive=False)
        with self.assertRaisesRegex(ValueError, "positive"):
            exclusive.validate(0)

    def test_frame_defaults_are_configuration_driven_and_recomputed(self):
        field = FrameField("custom", "Custom", timing_default=True, limit_to_note=True)
        for bpm, expected in ((120, 5), (600, 9)):
            timing = frame_timing("1", "80", bpm, (8,))
            self.assertEqual(field.parse(" ", timing), expected)
        self.assertEqual(field.preview("", None), "— ms")
        self.assertEqual(field.parse("0", timing), 0)

    def test_definitions_and_registry_are_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            BPM.minimum = -1
        with self.assertRaises(TypeError):
            ADVANCED_FIELDS["new"] = BPM

    def test_settings_use_their_field_definitions_for_validation_and_errors(self):
        timing = frame_timing("1", "80", 120, (8,))
        for name, definition in ADVANCED_FIELDS.items():
            invalid = "-0.1" if not definition.has_preview else "-1"
            with self.subTest(name=name):
                with self.assertRaises(ValueError) as raw_error:
                    parse_advanced_options({name: invalid}, True, timing)
                with self.assertRaises(ValueError) as field_error:
                    definition.parse(invalid, timing)
                self.assertEqual(str(raw_error.exception), str(field_error.exception))

    def test_fraction_keeps_exact_beats_and_calculates_duration(self):
        self.assertEqual(HOP.parse(("2", "48")), Fraction(1, 24))
        self.assertAlmostEqual(HOP.validate(Fraction(1, 24), 120, (3, 8)), 500 / 24)
        self.assertEqual(HOP.default((3, 8)), ("1", "24"))
        self.assertEqual(HOP.timing(("1", "100"), 123, (5,)).min_note_frames, 20)

    def test_fraction_subdivision_constraint_is_configured_per_definition(self):
        field = BeatFractionField("custom", "Custom duration")
        self.assertEqual(field.validate(Fraction(1, 4), 120, (8,)), 125)
        constrained = BeatFractionField("custom", "Custom duration", require_default_multiple=True)
        with self.assertRaisesRegex(ValueError, "Maximum allowed custom duration"):
            constrained.validate(Fraction(1, 4), 120, (8,))
        self.assertEqual(constrained.validate(Fraction(1, 16), 120, (8,)), 31.25)

    def test_fraction_feedback_avoids_cascading_upstream_errors(self):
        self.assertEqual(HOP.preview(("1", "24"), None, (3, 8)), "— ms")
        self.assertEqual(HOP.preview(("", ""), 120, None), "— ms")
        with self.assertRaisesRegex(ValueError, "positive integer"):
            HOP.preview(("x", "24"), None, (3, 8))
        with self.assertRaisesRegex(ValueError, "Maximum allowed hop length"):
            HOP.preview(("1", "8"), 120, (3, 8))

    def test_denominators_must_be_positive_integers(self):
        for values in ((), (0,), (-1,), (1.5,), (True,)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                DENOMINATORS.validate(values)

    def test_unrepresentable_durations_report_validation_errors(self):
        with self.assertRaisesRegex(ValueError, "too small or too large"):
            HOP.validate(Fraction(1, 10 ** 400), 120, (8,))
        with self.assertRaisesRegex(ValueError, "too large"):
            FrameField("custom", "Custom").preview(str(10 ** 400), frame_timing("1", "80", 120, (8,)))
