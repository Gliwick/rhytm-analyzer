"""Tests for refreshing notes without a graphical display."""

import queue
import unittest
from unittest.mock import Mock, patch

from rhythm.onset import Analysis, OnsetDetector
from rhythm.ui.settings import parse_settings
from tests.ui_helpers import make_app


class UpdateNotesTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.app.path = "audio.wav"
        self.app.root = Mock()
        self.settings = parse_settings("120", "100", (2,), "1", "20", False, {})
        self.app.settings_panel.read_settings.return_value = self.settings
        self.app.start_analysis = Mock()

    def test_each_update_runs_analysis_with_current_settings(self):
        self.app.update_notes()
        settings = parse_settings("120", "100", (2,), "1", "10", True, {"delta": "0.3"})
        self.app.settings_panel.read_settings.return_value = settings
        self.app.update_notes()
        self.assertEqual(self.app.start_analysis.call_count, 2)
        self.app.start_analysis.assert_called_with(
            "audio.wav", settings
        )

    @patch("rhythm.ui.app.messagebox.showerror")
    def test_invalid_settings_do_not_start_analysis(self, show_error):
        self.app.settings_panel.read_settings.side_effect = ValueError("Invalid hop length")
        self.app.update_notes()
        self.app.start_analysis.assert_not_called()
        show_error.assert_called_once()

    def test_finished_analysis_displays_results_without_starting_again(self):
        self.app.results = queue.Queue()
        result = Mock()
        self.app.results.put(result)
        self.app.progress = Mock()
        self.app.choose_button = Mock()
        self.app.display_notes = Mock()
        self.app.poll_results()
        self.assertIs(self.app.analysis, result)
        self.app.display_notes.assert_called_once()
        self.app.start_analysis.assert_not_called()

    @patch("rhythm.ui.app.OnsetApp.show_note_error")
    def test_note_conversion_error_clears_previous_results(self, show_error):
        self.app.analysis = Mock(timestamps=(150_000, 250_000), duration=1.0)
        self.app.analysis_settings = parse_settings("120", "0", (2,), "1", "20", False, {})
        self.app.notes = [Mock()]
        self.app.timestamps = (0,)
        self.app.table = Mock()
        self.app.copy_button = Mock()
        self.app.export_button = Mock()
        self.app.status = Mock()

        self.app.display_notes()

        self.assertEqual(self.app.notes, [])
        self.assertEqual(self.app.timestamps, ())
        self.app.table.clear.assert_called_once_with()
        self.app.copy_button.configure.assert_called_once_with(state="disabled")
        self.app.export_button.configure.assert_called_once_with(state="disabled")
        self.app.status.set.assert_called_once_with("Could not calculate note values.")
        show_error.assert_called_once()
        message, log = show_error.call_args.args
        self.assertEqual(message, "First onset duration must round to zero.")
        self.assertIn("Audio file: audio.wav", log)
        self.assertIn("timestamps_us=[150000, 250000]", log)
        self.assertIn("duration_us=150000.0", log)
        self.assertIn("ValueError: First onset duration must round to zero.", log)

    @patch("rhythm.ui.app.tk")
    @patch("rhythm.ui.app.ttk")
    def test_error_dialog_export_button_saves_captured_log(self, ttk, tk):
        self.app.export_note_logs = Mock()
        self.app.show_note_error("Duration rounds to zero.", "captured log")
        buttons = [call.kwargs for call in ttk.Button.call_args_list]
        export = next(button for button in buttons if button["text"] == "Export logs")
        export["command"]()
        self.app.export_note_logs.assert_called_once_with("captured log", tk.Toplevel.return_value)
        self.app.root.wait_window.assert_called_once_with(tk.Toplevel.return_value)

    @patch("rhythm.ui.app.filedialog.askopenfilename", return_value="")
    def test_cancel_file_selection_preserves_current_path(self, _dialog):
        self.app.choose_file()
        self.assertEqual(self.app.path, "audio.wav")
        self.app.start_analysis.assert_not_called()

    @patch("rhythm.ui.app.filedialog.askopenfilename", return_value="new.wav")
    def test_file_selection_uses_validated_snapshot(self, _dialog):
        self.app.choose_file()
        self.assertEqual(self.app.path, "new.wav")
        self.app.start_analysis.assert_called_once_with("new.wav", self.settings)

    @patch("rhythm.ui.app.filedialog.askopenfilename")
    @patch("rhythm.ui.app.messagebox.showerror")
    def test_invalid_settings_do_not_open_file_dialog(self, show_error, dialog):
        self.app.settings_panel.read_settings.side_effect = ValueError("Invalid settings")
        self.app.choose_file()
        dialog.assert_not_called()
        show_error.assert_called_once()

    @patch("rhythm.ui.app.messagebox.showerror")
    def test_analysis_error_restores_controls(self, show_error):
        self.app.results.put(ValueError("bad audio"))
        self.app.poll_results()
        self.app.progress.stop.assert_called_once()
        self.app.choose_button.configure.assert_called_with(state="normal")
        self.app.update_button.configure.assert_called_with(state="normal")
        show_error.assert_called_once()
        self.app.table.show_notes.assert_not_called()

    def test_worker_queues_results_and_errors_without_reading_widgets(self):
        result = Analysis((0, 500_000), 1)
        self.app.detector.detect.return_value = result
        self.app.analyze("audio.wav", self.settings)
        self.app.detector.detect.assert_called_once_with("audio.wav", **self.settings.detector_kwargs())
        self.assertIs(self.app.results.get_nowait(), result)
        self.app.settings_panel.read_settings.assert_not_called()
        error = ValueError("bad audio")
        self.app.detector.detect.side_effect = error
        self.app.analyze("audio.wav", self.settings)
        self.assertIs(self.app.results.get_nowait(), error)

    @patch("rhythm.ui.app.messagebox.showerror")
    def test_audio_dependent_detector_error_is_reported_by_the_ui(self, show_error):
        # This form is valid; only detection can determine its audio is too short.
        self.app.detector = OnsetDetector()
        librosa = Mock()
        librosa.load.return_value = ([0] * 100, 1000)
        librosa.onset.onset_strength.return_value = [1]
        with patch.dict("sys.modules", {"librosa": librosa}):
            self.app.analyze("short.wav", self.settings)
        self.app.poll_results()
        self.assertIn("ValueError: Offset is beyond the available onset frames.",
                      show_error.call_args.args[1])
        self.app.update_button.configure.assert_called_with(state="normal")
        self.app.table.show_notes.assert_not_called()

    @patch("rhythm.ui.app.threading.Thread")
    def test_analysis_captures_settings_and_displays_using_that_snapshot(self, thread):
        from rhythm.ui.app import OnsetApp
        OnsetApp.start_analysis(self.app, "audio.wav", self.settings)
        thread.assert_called_once_with(target=self.app.analyze,
                                       args=("audio.wav", self.settings), daemon=True)
        self.app.update_button.configure.assert_called_with(state="disabled")
        self.app.settings_panel.read_settings.return_value = parse_settings(
            "60", "0", (4,), "1", "20", False, {})
        self.app.analysis = Analysis((0, 100_000, 600_000, 1_100_000), 1.1)
        self.app.display_notes()
        self.assertIs(self.app.analysis_settings, self.settings)
        self.assertEqual(self.app.timestamps, (100_000, 600_000))
        self.assertEqual([(n.numerator, n.denominator) for n in self.app.notes], [(1, 1)])
        self.app.table.show_notes.assert_called_once_with(self.app.timestamps, self.app.notes)

    def test_update_without_file_does_not_read_settings(self):
        self.app.path = None
        self.app.update_notes()
        self.app.settings_panel.read_settings.assert_not_called()

    def test_copy_uses_note_values(self):
        from fractions import Fraction
        self.app.notes = [Fraction(1, 2), Fraction(1, 4)]
        self.app.copy_timestamps()
        self.app.root.clipboard_append.assert_called_once_with("1/2\n1/4")

    def test_close_cancels_poll_and_destroys_window(self):
        self.app.close()
        self.app.root.after_cancel.assert_called_once_with(self.app.poll_id)
        self.app.root.destroy.assert_called_once()
