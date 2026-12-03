"""Tests for refreshing notes without a graphical display."""

import queue
import unittest
from unittest.mock import Mock, patch

from ui import OnsetApp


class UpdateNotesTests(unittest.TestCase):
    def setUp(self):
        self.app = OnsetApp.__new__(OnsetApp)
        self.app.path = "audio.wav"
        self.app.root = Mock()
        self.app.get_advanced_options = Mock(return_value={"hop_length_ms": 25.0})
        self.app.get_offset = Mock(return_value=100.0)
        self.app.start_analysis = Mock()

    def test_each_update_runs_analysis_with_current_settings(self):
        self.app.update_notes()
        self.app.get_advanced_options.return_value = {"hop_length_ms": 50.0, "delta": 0.3}
        self.app.update_notes()
        self.assertEqual(self.app.start_analysis.call_count, 2)
        self.app.start_analysis.assert_called_with(
            "audio.wav", {"hop_length_ms": 50.0, "delta": 0.3, "offset_ms": 100.0}
        )

    @patch("ui.messagebox.showerror")
    def test_invalid_settings_do_not_start_analysis(self, show_error):
        self.app.get_advanced_options.side_effect = ValueError("Invalid hop length")
        self.app.update_notes()
        self.app.start_analysis.assert_not_called()
        show_error.assert_called_once()

    def test_finished_analysis_displays_results_without_starting_again(self):
        self.app.results = queue.Queue()
        result = Mock()
        self.app.results.put(result)
        self.app.progress = Mock()
        self.app.choose_button = Mock()
        self.app.update_button = Mock()
        self.app.display_notes = Mock()
        self.app.poll_results()
        self.assertIs(self.app.analysis, result)
        self.app.display_notes.assert_called_once()
        self.app.start_analysis.assert_not_called()

    @patch("ui.messagebox.showerror")
    def test_note_conversion_error_clears_previous_results(self, show_error):
        self.app.analysis = Mock(timestamps=(0, 100_000), duration=1.0)
        self.app.analysis_settings = (120, (2,), 0)
        self.app.notes = [Mock()]
        self.app.timestamps = (0,)
        self.app.table = Mock()
        self.app.table.get_children.return_value = ("old-row",)
        self.app.copy_button = Mock()
        self.app.export_button = Mock()
        self.app.status = Mock()

        self.app.display_notes()

        self.assertEqual(self.app.notes, [])
        self.assertEqual(self.app.timestamps, ())
        self.app.table.delete.assert_called_once_with("old-row")
        self.app.copy_button.configure.assert_called_once_with(state="disabled")
        self.app.export_button.configure.assert_called_once_with(state="disabled")
        self.app.status.set.assert_called_once_with("Could not calculate note values.")
        show_error.assert_called_once()


if __name__ == "__main__":
    unittest.main()
