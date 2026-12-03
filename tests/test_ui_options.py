"""Tests for advanced onset settings without a graphical display."""

import unittest
from unittest.mock import Mock

from ui import OnsetApp, calculated_wait_ms, hop_length_ms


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

    def test_default_tracks_selection_without_overwriting_custom_value(self):
        app = OnsetApp.__new__(OnsetApp)
        import tkinter as tk
        interp = tk.Tcl()
        app.hop_numerator = tk.StringVar(interp, value="1")
        app.hop_denominator = tk.StringVar(interp, value="12")
        app._default_hop = ("1", "12")
        app.denominators = {3: Mock(get=Mock(return_value=True)), 8: Mock(get=Mock(return_value=True))}
        app.update_default_hop()
        self.assertEqual(app.hop_denominator.get(), "24")
        app.hop_denominator.set("48")
        app.denominators[8].get.return_value = False
        app.update_default_hop()
        self.assertEqual(app.hop_denominator.get(), "48")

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
        app.hop_numerator = Mock(get=Mock(return_value="1"))
        app.hop_denominator = Mock(get=Mock(return_value="8"))
        app.denominators = {2: Mock(get=Mock(return_value=True)),
                            8: Mock(get=Mock(return_value=True))}
        self.assertEqual(app.get_advanced_options(), {"hop_length_ms": 62.5, "pre_max": 30, "wait": 31.25})
        app.calculate_wait.get.return_value = False
        app.advanced_fields["wait"].get.return_value = "15"
        self.assertEqual(app.get_advanced_options(), {"hop_length_ms": 62.5, "pre_max": 30, "wait": 15})
        app.advanced_enabled.get.return_value = False
        self.assertEqual(app.get_advanced_options(), {"hop_length_ms": 62.5, "pre_max": 30})

    def test_peak_limits_and_defaults(self):
        app = OnsetApp.__new__(OnsetApp)
        app.advanced_enabled = Mock(get=Mock(return_value=True))
        app.calculate_wait = Mock(get=Mock(return_value=False))
        app.bpm = Mock(get=Mock(return_value="120"))
        app.hop_numerator = Mock(get=Mock(return_value="1"))
        app.hop_denominator = Mock(get=Mock(return_value="8"))
        app.denominators = {8: Mock(get=Mock(return_value=True))}
        app.advanced_fields = {name: Mock(get=Mock(return_value="")) for name in ("pre_max", "post_max")}
        self.assertEqual(app.get_advanced_options(), {"hop_length_ms": 62.5, "pre_max": 30})
        for name in ("pre_max", "post_max"):
            for value in ("62.5", "63"):
                app.advanced_fields[name].get.return_value = value
                with self.subTest(name=name, value=value), self.assertRaisesRegex(ValueError, "must be less"):
                    app.get_advanced_options()
            app.advanced_fields[name].get.return_value = "62.4"
            self.assertEqual(app.get_advanced_options()[name], 62.4)
            app.advanced_fields[name].get.return_value = ""
        app.bpm.get.return_value = "300"
        self.assertEqual(app.get_advanced_options()["pre_max"], 25)
