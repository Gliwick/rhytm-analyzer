"""Tests for advanced onset settings without a graphical display."""

import unittest
from unittest.mock import Mock

from ui import OnsetApp, hop_length_ms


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

    def make_options_app(self, hop_denominator="80"):
        app = OnsetApp.__new__(OnsetApp)
        app.advanced_enabled = Mock(get=Mock(return_value=True))
        app.bpm = Mock(get=Mock(return_value="120"))
        app.hop_numerator = Mock(get=Mock(return_value="1"))
        app.hop_denominator = Mock(get=Mock(return_value=hop_denominator))
        app.denominators = {8: Mock(get=Mock(return_value=True))}
        app.advanced_fields = {name: Mock(get=Mock(return_value=""))
                               for name in ("pre_max", "post_max", "pre_avg", "post_avg", "wait", "delta")}
        return app

    def test_frame_defaults(self):
        app = self.make_options_app()
        # 6.25 ms hops: nearest to 30 ms is 5 frames; shortest note is 10.
        self.assertEqual(app.get_advanced_options(),
                         {"hop_length_ms": 6.25, "pre_max": 5, "wait": 5})
        app.advanced_enabled.get.return_value = False
        self.assertEqual(app.get_advanced_options()["wait"], 5)
        app.bpm.get.return_value = "600"
        self.assertEqual(app.get_advanced_options()["pre_max"], 9)
        self.assertEqual(app.get_advanced_options()["wait"], 9)
        # A shortest note of one hop leaves only zero as the default.
        app.hop_denominator.get.return_value = "8"
        self.assertEqual(app.get_advanced_options()["pre_max"], 0)
        self.assertEqual(app.get_advanced_options()["wait"], 0)

    def test_peak_limits_are_strict_in_frames(self):
        app = self.make_options_app()
        for name in ("pre_max", "post_max", "wait"):
            for value in ("10", "11"):
                app.advanced_fields[name].get.return_value = value
                with self.subTest(name=name, value=value), self.assertRaisesRegex(
                    ValueError, r"less than 10 hop frames.*Maximum allowed: 9 hop frames \(56\.25 ms\)"
                ):
                    app.get_advanced_options()
            app.advanced_fields[name].get.return_value = "9"
            self.assertEqual(app.get_advanced_options()[name], 9)
            app.advanced_fields[name].get.return_value = ""

    def test_frame_fields_require_integers_and_librosa_ranges(self):
        app = self.make_options_app()
        for name in ("pre_max", "post_max", "pre_avg", "post_avg", "wait"):
            for value in ("1.5", "1.0", "nan", "inf", "invalid", "-1"):
                app.advanced_fields[name].get.return_value = value
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    app.get_advanced_options()
            app.advanced_fields[name].get.return_value = "0"
            if name.startswith("post"):
                with self.assertRaisesRegex(ValueError, "positive"):
                    app.get_advanced_options()
            else:
                self.assertEqual(app.get_advanced_options()[name], 0)
            app.advanced_fields[name].get.return_value = ""
        for name in ("pre_avg", "post_avg"):
            app.advanced_fields[name].get.return_value = "20"
            self.assertEqual(app.get_advanced_options()[name], 20)
        app.advanced_fields["delta"].get.return_value = "0.2"
        self.assertEqual(app.get_advanced_options()["delta"], 0.2)

    def test_hop_ms_display_handles_edits_and_invalid_settings(self):
        app = OnsetApp.__new__(OnsetApp)
        app.bpm = Mock(get=Mock(return_value="120"))
        app.hop_numerator = Mock(get=Mock(return_value="1"))
        app.hop_denominator = Mock(get=Mock(return_value="8"))
        app.denominators = {8: Mock(get=Mock(return_value=True))}
        app.hop_ms_display = Mock()
        app.update_hop_ms_display()
        app.hop_ms_display.set.assert_called_with("62.500 ms")
        app.bpm.get.return_value = "60"
        app.update_hop_ms_display()
        app.hop_ms_display.set.assert_called_with("125.000 ms")
        app.hop_denominator.get.return_value = "16"
        app.update_hop_ms_display()
        app.hop_ms_display.set.assert_called_with("62.500 ms")
        for value in ("", "invalid", "0", "nan"):
            app.bpm.get.return_value = value
            app.update_hop_ms_display()
            app.hop_ms_display.set.assert_called_with("— ms")

    def test_advanced_ms_displays_show_defaults_and_edits(self):
        app = self.make_options_app()
        app.advanced_ms_displays = {name: Mock() for name in app.advanced_fields if name != "delta"}
        app.update_advanced_ms_displays()
        for name, expected in (("pre_max", "31.250 ms"), ("wait", "31.250 ms"),
                               ("post_max", "≈ 6.250 ms"), ("pre_avg", "≈ 100.000 ms"),
                               ("post_avg", "≈ 106.250 ms")):
            app.advanced_ms_displays[name].set.assert_called_with(expected)
        app.advanced_fields["pre_max"].get.return_value = "2"
        app.update_advanced_ms_displays()
        app.advanced_ms_displays["pre_max"].set.assert_called_with("12.500 ms")
        app.bpm.get.return_value = "60"
        app.update_advanced_ms_displays()
        app.advanced_ms_displays["pre_max"].set.assert_called_with("25.000 ms")
        app.advanced_fields["wait"].get.return_value = "2"
        app.update_advanced_ms_displays()
        app.advanced_ms_displays["wait"].set.assert_called_with("25.000 ms")
        app.advanced_fields["pre_max"].get.return_value = "1.5"
        app.update_advanced_ms_displays()
        app.advanced_ms_displays["pre_max"].set.assert_called_with("— ms")
        app.bpm.get.return_value = ""
        app.update_advanced_ms_displays()
        for display in app.advanced_ms_displays.values():
            display.set.assert_called_with("— ms")
