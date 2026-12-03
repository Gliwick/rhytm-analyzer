"""Input and dependency tests using real Tcl variables and mocked widgets."""

from contextlib import ExitStack
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from rhythm.ui.fields import ADVANCED_FIELDS, BPM
from rhythm.ui.settings import frame_timing
from rhythm.ui.field_components import EntryField
from rhythm.ui.settings_panel import SettingsPanel


class FieldComponentTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tcl()
        self.patches = self.enterContext(ExitStack())
        # Exercise real constructors, variables, traces, and field behavior while
        # replacing only operations that require a graphical display.
        def init_frame(frame, master=None, **_kwargs):
            frame.master = master
            frame.tk = master.tk
            for method in ("columnconfigure", "grid", "pack", "pack_forget", "bind"):
                setattr(frame, method, Mock())
        self.patches.enter_context(patch.object(ttk.Frame, "__init__", init_frame))
        for widget in ("Label", "Entry", "Checkbutton", "Button"):
            self.patches.enter_context(patch.object(ttk, widget))

    def panel(self):
        return SettingsPanel(self.root, on_update=Mock())

    def test_entry_errors_appear_and_clear_on_edits(self):
        changed = Mock()
        field = EntryField(self.root, BPM, initial="120", on_change=changed)
        field.variable.set("invalid")
        self.assertEqual(field.error.get(), "BPM must be a positive finite number.")
        field.error_label.grid.assert_called()
        field.variable.set("90")
        self.assertEqual(field.error.get(), "")
        self.assertEqual(field.read(), 90)
        field.error_label.grid_remove.assert_called()
        self.assertEqual(changed.call_count, 2)

    def test_shared_frame_entry_revalidates_when_timing_changes(self):
        field = EntryField(self.root, ADVANCED_FIELDS["wait"], initial="9")
        field.set_timing(frame_timing("1", "80", 120, (8,)))
        self.assertEqual(field.preview.get(), "56.250 ms")
        field.set_timing(frame_timing("1", "40", 120, (8,)))
        self.assertIn("less than 5 hop frames", field.error.get())
        self.assertEqual(field.preview.get(), "— ms")
        field.set_timing(None)
        self.assertEqual(field.error.get(), "")
        field.variable.set("x")
        self.assertIn("integer number of hop frames", field.error.get())

    def test_wrapped_feedback_tracks_component_width(self):
        field = EntryField(self.root, BPM)
        field._resize_feedback(SimpleNamespace(width=180))
        field.error_label.configure.assert_called_with(wraplength=180)

    def test_defaults_follow_selection_but_custom_hop_is_preserved(self):
        panel = self.panel()
        panel.denominators.variables[8].set(True)
        self.assertEqual(panel.hop.raw_value(), ("1", "24"))
        panel.hop.set_raw(("1", "48"))
        panel.denominators.variables[12].set(False)
        self.assertEqual(panel.hop.raw_value(), ("1", "48"))
        self.assertEqual(panel.hop.error.get(), "")
        self.assertEqual(panel.hop.preview.get(), "10.417 ms")

    def test_fraction_changes_are_one_notification(self):
        panel = self.panel()
        panel.hop.on_change = Mock(wraps=panel.update_timing)
        panel.hop.set_raw(("1", "24"))
        panel.hop.on_change.assert_called_once_with()
        self.assertEqual(panel.hop.preview.get(), "20.833 ms")

    def test_invalid_dependencies_do_not_duplicate_errors(self):
        panel = self.panel()
        panel.bpm.variable.set("invalid")
        self.assertTrue(panel.bpm.error.get())
        self.assertEqual(panel.hop.error.get(), "")
        self.assertEqual(panel.hop.preview.get(), "— ms")
        panel.bpm.variable.set("120")
        panel.denominators.variables[12].set(False)
        self.assertTrue(panel.denominators.error.get())
        self.assertEqual(panel.hop.raw_value(), ("", ""))
        self.assertEqual(panel.hop.error.get(), "")
        panel.denominators.variables[8].set(True)
        self.assertEqual(panel.denominators.error.get(), "")
        self.assertEqual(panel.hop.raw_value(), ("1", "8"))
        self.assertEqual(panel.hop.preview.get(), "62.500 ms")

    def test_independent_errors_remain_visible_without_timing(self):
        panel = self.panel()
        panel.advanced.enabled.set(True)
        panel.bpm.variable.set("invalid")
        panel.hop.set_raw(("x", "12"))
        panel.offset.variable.set("-1")
        panel.advanced.fields["delta"].variable.set("nan")
        panel.advanced.fields["post_avg"].variable.set("0")
        self.assertIn("positive integer", panel.hop.error.get())
        self.assertIn("Offset", panel.offset.error.get())
        self.assertIn("Delta", panel.advanced.fields["delta"].error.get())
        self.assertIn("positive", panel.advanced.fields["post_avg"].error.get())

    def test_advanced_toggle_ignores_invalid_edits_and_restores_feedback(self):
        panel = self.panel()
        field = panel.advanced.fields["wait"]
        field.variable.set("invalid")
        self.assertEqual(field.error.get(), "")
        settings = panel.read_settings()
        self.assertEqual(dict(settings.advanced_options), {"pre_max": 0, "wait": 0})
        panel.advanced.enabled.set(True)
        self.assertIn("integer number of hop frames", field.error.get())
        with self.assertRaises(ValueError):
            panel.read_settings()
        panel.advanced.enabled.set(False)
        self.assertEqual(field.error.get(), "")
        panel.read_settings()

    def test_editing_hop_refreshes_limits_and_tempo_refreshes_previews(self):
        panel = self.panel()
        panel.advanced.enabled.set(True)
        panel.hop.set_raw(("1", "120"))
        field = panel.advanced.fields["wait"]
        field.variable.set("9")
        self.assertEqual(field.preview.get(), "37.500 ms")
        panel.bpm.variable.set("60")
        self.assertEqual(field.preview.get(), "75.000 ms")
        panel.hop.set_raw(("1", "12"))
        self.assertIn("less than 1 hop frames", field.error.get())
        field.variable.set("0")
        self.assertEqual(field.error.get(), "")
        self.assertEqual(field.preview.get(), "0.000 ms")
