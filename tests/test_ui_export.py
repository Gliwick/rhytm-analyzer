"""Tests for CSV export without a graphical display."""

import csv
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tests.ui_helpers import make_app
from rhythm.csv_export import export_notes_csv


class ExportTests(unittest.TestCase):
    def test_standalone_export_uses_consecutive_onset_times(self):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "result.csv"
            export_notes_csv(destination, [0, 500_000, 1_250_000, 2_000_000],
                             [Fraction(7, 3), Fraction(1, 2), Fraction(2)])
            with destination.open(newline="", encoding="utf-8") as file:
                rows = list(csv.reader(file))
            self.assertEqual([row[2] for row in rows[1:]], ["2 1/3", "1/2", "2"])
            self.assertEqual([row[1] for row in rows[1:]], ["0.500", "0.750", "0.750"])
            self.assertEqual([row[3] for row in rows[1:]], ["0.500", "1.250", "2.000"])

    def setUp(self):
        self.app = make_app()
        self.app.path = "/audio/example.track.wav"
        self.app.root = Mock()
        self.app.status = Mock()
        self.app.timestamps = (1_250_000, 62_500_000, 63_000_000)
        self.app.notes = [Fraction(1, 2), Fraction(1, 4)]
        self.app.excel_compatible = Mock()
        self.app.excel_compatible.get.return_value = True

    @patch("rhythm.ui.app.filedialog.asksaveasfilename")
    def test_exports_complete_note_log_as_utf8(self, save_dialog):
        log = "Audio file: пример.wav\nFraction(1, 2)\n"
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "debug.log"
            save_dialog.return_value = str(destination)
            self.app.export_note_logs(log, self.app.root)
            self.assertEqual(destination.read_text(encoding="utf-8"), log)
        options = save_dialog.call_args.kwargs
        self.assertEqual(options["initialfile"], "example.track_note_values.log")
        self.assertEqual(options["defaultextension"], ".log")
        self.assertIs(options["parent"], self.app.root)

    @patch("rhythm.ui.app.filedialog.asksaveasfilename", return_value="")
    def test_cancel_log_export_preserves_status(self, _save_dialog):
        self.app.export_note_logs("log", self.app.root)
        self.app.status.set.assert_not_called()

    @patch("rhythm.ui.app.messagebox.showerror")
    @patch("rhythm.ui.app.filedialog.asksaveasfilename", return_value="/missing/directory/debug.log")
    def test_log_write_failure_is_reported(self, _save_dialog, show_error):
        self.app.export_note_logs("log", self.app.root)
        show_error.assert_called_once()
        self.assertIs(show_error.call_args.kwargs["parent"], self.app.root)
        self.app.status.set.assert_not_called()

    @patch("rhythm.ui.app.filedialog.asksaveasfilename")
    def test_exports_displayed_values_and_defaults(self, save_dialog):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "result.csv"
            save_dialog.return_value = str(destination)
            self.app.export_csv()
            with destination.open(newline="", encoding="utf-8") as file:
                self.assertEqual(file.readline(), "sep=,\r\n")
                self.assertEqual(list(csv.reader(file)), [
                    ["Start ([m:]ss.mmm)", "Interval (time)", "Interval (beats)", "End ([m:]ss.mmm)"],
                    ["1.250", "1:01.250", '="1/2"', "1:02.500"],
                    ["1:02.500", "0.500", '="1/4"', "1:03.000"],
                ])
        self.assertEqual(save_dialog.call_args.kwargs["initialdir"], "/audio")
        self.assertEqual(save_dialog.call_args.kwargs["initialfile"], "example.track_notes.csv")

    @patch("rhythm.ui.app.filedialog.asksaveasfilename")
    def test_exports_plain_csv_when_excel_compatibility_is_disabled(self, save_dialog):
        self.app.excel_compatible.get.return_value = False
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "result.csv"
            save_dialog.return_value = str(destination)
            self.app.export_csv()
            with destination.open(newline="", encoding="utf-8") as file:
                self.assertEqual(list(csv.reader(file)), [
                    ["Start ([m:]ss.mmm)", "Interval (time)", "Interval (beats)", "End ([m:]ss.mmm)"],
                    ["1.250", "1:01.250", "1/2", "1:02.500"],
                    ["1:02.500", "0.500", "1/4", "1:03.000"],
                ])

    @patch("rhythm.ui.app.filedialog.asksaveasfilename", return_value="")
    def test_cancel_does_not_update_status(self, _save_dialog):
        self.app.export_csv()
        self.app.status.set.assert_not_called()

    @patch("rhythm.ui.app.messagebox.showerror")
    @patch("rhythm.ui.app.filedialog.asksaveasfilename", return_value="/missing/directory/out.csv")
    def test_write_error_is_reported(self, _save_dialog, show_error):
        self.app.export_csv()
        show_error.assert_called_once()
        self.app.status.set.assert_not_called()

    @patch("rhythm.ui.app.filedialog.asksaveasfilename")
    def test_selection_applies_to_copy_and_export(self, save_dialog):
        self.app.only_selected.get.return_value = True
        self.app.table.selected_indices.return_value = [1]
        self.app.copy_timestamps()
        self.app.root.clipboard_append.assert_called_once_with("1/4")
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "result.csv"
            save_dialog.return_value = str(destination)
            self.app.export_csv()
            with destination.open(newline="", encoding="utf-8") as file:
                file.readline()
                self.assertEqual(list(csv.reader(file))[1:], [["1:02.500", "0.500", '="1/4"', "1:03.000"]])

    @patch("rhythm.ui.app.filedialog.asksaveasfilename")
    def test_empty_selection_does_not_copy_or_export(self, save_dialog):
        self.app.only_selected.get.return_value = True
        self.app.table.selected_indices.return_value = []
        self.app.copy_timestamps()
        self.app.export_csv()
        self.app.root.clipboard_clear.assert_not_called()
        save_dialog.assert_not_called()
        self.app.status.set.assert_called_with("Select at least one line first.")
