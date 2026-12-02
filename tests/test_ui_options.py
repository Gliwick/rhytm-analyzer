"""Tests for advanced onset settings without a graphical display."""

import unittest
from unittest.mock import Mock

from ui import OnsetApp, calculated_wait_ms


class AdvancedOptionsTests(unittest.TestCase):
    def test_calculated_wait_uses_largest_selected_denominator(self):
        self.assertEqual(calculated_wait_ms(120, (2, 8)), 31.25)
        self.assertEqual(calculated_wait_ms(60, (4,)), 125)

    def test_calculated_wait_requires_valid_tempo_and_denominators(self):
        for bpm, denominators in ((0, (2,)), (float("nan"), (2,)), (120, ()), (120, (0,))):
            with self.subTest(bpm=bpm, denominators=denominators), self.assertRaises(ValueError):
                calculated_wait_ms(bpm, denominators)

    def test_toggle_controls_wait_used_for_analysis(self):
        app = OnsetApp.__new__(OnsetApp)
        app.advanced_enabled = Mock(get=Mock(return_value=True))
        app.calculate_wait = Mock(get=Mock(return_value=True))
        app.advanced_fields = {"wait": Mock(get=Mock(return_value="invalid"))}
        app.bpm = Mock(get=Mock(return_value="120"))
        app.denominators = {2: Mock(get=Mock(return_value=True)),
                            8: Mock(get=Mock(return_value=True))}
        self.assertEqual(app.get_advanced_options(), {"wait": 31.25})
        app.calculate_wait.get.return_value = False
        app.advanced_fields["wait"].get.return_value = "15"
        self.assertEqual(app.get_advanced_options(), {"wait": 15})
        app.advanced_enabled.get.return_value = False
        self.assertEqual(app.get_advanced_options(), {})
