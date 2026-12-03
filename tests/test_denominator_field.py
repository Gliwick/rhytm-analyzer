"""Denominator parsing and validation without UI widgets."""

import unittest

from rhythm.ui.denominator_field import DENOMINATORS


class DenominatorFieldTests(unittest.TestCase):
    def test_presets_and_initial_selection(self):
        self.assertEqual(DENOMINATORS.choices, (2, 3, 4, 6))
        self.assertEqual(DENOMINATORS.initial, (6,))

    def test_custom_values_supplement_presets_and_deduplicate_in_order(self):
        self.assertEqual(DENOMINATORS.parse((3, 6), "5, 8, 12, 16, 6, 5", True), (3, 6, 5, 8, 12, 16))

    def test_custom_only_values_allow_whitespace_around_commas(self):
        self.assertEqual(DENOMINATORS.parse((), " \t5 \t,\n 7 , 0011 \r", True), (5, 7, 11))
        self.assertEqual(DENOMINATORS.parse((), "1, +2", True), (1, 2))

    def test_blank_custom_input_contributes_no_values(self):
        for raw in ("", " \t\n"):
            with self.subTest(raw=raw):
                self.assertEqual(DENOMINATORS.parse((12,), raw, True), (12,))
                with self.assertRaises(ValueError):
                    DENOMINATORS.parse((), raw, True)

    def test_disabled_custom_input_is_ignored(self):
        for raw in ("5, 7", "invalid", "0", "5,,7"):
            with self.subTest(raw=raw):
                self.assertEqual(DENOMINATORS.parse((12,), raw, False), (12,))
                with self.assertRaises(ValueError):
                    DENOMINATORS.parse((), raw, False)

    def test_invalid_custom_values_are_rejected_even_with_valid_presets(self):
        for raw in ("0", "-5", "1.5", "1/5", "five", "5 7", "5\t7",
                    "5,,7", ",5", "5,", "5, \t,7", "1_000", "1e2", "nan", "inf"):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "positive integers.*commas"):
                DENOMINATORS.parse((12,), raw, True)

    def test_typed_values_are_validated_before_deduplication(self):
        for values in ((), (0,), (-1,), (1.5,), (1, True)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                DENOMINATORS.parse(values)
        with self.assertRaises(ValueError):
            DENOMINATORS.parse((0,), "5", True)
