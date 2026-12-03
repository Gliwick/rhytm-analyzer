"""Tkinter interface for selecting audio and presenting onset timestamps."""

import queue
import threading
import tkinter as tk
from fractions import Fraction
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from rhythm.onset import Analysis, OnsetDetector
from rhythm.note_values import beat_positions, note_values
from rhythm.csv_export import export_notes_csv, format_time
from rhythm.ui.settings import AnalysisSettings
from rhythm.ui.settings_panel import SettingsPanel
from rhythm.ui.results_table import ResultsTable


class OnsetApp:
    """Display results and run the supplied detector in a background thread."""

    def __init__(self, root: tk.Tk, detector: OnsetDetector) -> None:
        self.root = root
        self.detector = detector
        self.results: queue.Queue[Analysis | Exception] = queue.Queue()
        self.timestamps: tuple[int, ...] = ()
        self.analysis: Analysis | None = None
        self.path: str | None = None
        self.notes: list[Fraction] = []
        root.title("Rhythm — onset timestamps")
        root.geometry("700x660")
        root.minsize(440, 360)

        content = ttk.Frame(root, padding=20)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Note values", font=("", 20, "bold")).pack(
            anchor="w"
        )
        ttk.Label(
            content, text="Choose an audio file and set the tempo to estimate note durations."
        ).pack(anchor="w", pady=(6, 16))

        controls = ttk.Frame(content)
        controls.pack(fill="x")
        self.choose_button = ttk.Button(
            controls, text="Select audio file…", command=self.choose_file
        )
        self.choose_button.pack(side="left")
        self.update_button = ttk.Button(
            controls, text="Update notes", command=self.update_notes
        )
        self.update_button.pack(side="left", padx=(8, 0))

        self.settings_panel = SettingsPanel(content)
        self.settings_panel.pack(fill="x", pady=(12, 0))

        file_info = ttk.Frame(content)
        file_info.pack(fill="x", pady=(12, 8))
        file_info.columnconfigure(0, weight=1)
        self.filename = tk.StringVar(root, value="No file selected")
        filename_label = ttk.Label(file_info, textvariable=self.filename, wraplength=570)
        filename_label.grid(row=0, column=0, sticky="w")
        filename_label.bind(
            "<Configure>", lambda event: filename_label.configure(wraplength=event.width)
        )
        self.audio_summary = tk.StringVar(root, value="")
        ttk.Label(file_info, textvariable=self.audio_summary).grid(
            row=0, column=1, sticky="e", padx=(12, 0)
        )

        self.table = ResultsTable(content)
        self.table.pack(fill="both", expand=True)

        result_controls = ttk.Frame(content)
        result_controls.pack(fill="x", pady=(8, 0))
        self.copy_button = ttk.Button(
            result_controls, text="Copy note values", command=self.copy_timestamps,
            state="disabled",
        )
        self.copy_button.pack(side="right")
        self.export_button = ttk.Button(
            result_controls, text="Export CSV…", command=self.export_csv,
            state="disabled",
        )
        self.export_button.pack(side="right", padx=(0, 8))

        self.only_selected = tk.BooleanVar(root, value=False)
        ttk.Checkbutton(content, text="Only selected lines", variable=self.only_selected).pack(
            anchor="e", pady=(6, 0)
        )
        self.excel_compatible = tk.BooleanVar(root, value=True)
        ttk.Checkbutton(content, text="Excel-compatible CSV", variable=self.excel_compatible).pack(
            anchor="e", pady=(6, 0)
        )

        self.progress = ttk.Progressbar(content, mode="indeterminate")
        self.progress.pack(fill="x", pady=(12, 8))
        self.status = tk.StringVar(root, value="Ready. Timestamps are measured from the file's start.")
        status_label = ttk.Label(content, textvariable=self.status, wraplength=570)
        status_label.pack(fill="x")
        status_label.bind(
            "<Configure>", lambda event: status_label.configure(wraplength=event.width)
        )
        self.poll_id = root.after(100, self.poll_results)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def choose_file(self) -> None:
        try:
            settings = self.settings_panel.read_settings()
        except ValueError as error:
            messagebox.showerror(
                "Invalid settings",
                str(error),
                parent=self.root,
            )
            return
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Select an audio file",
            filetypes=[
                ("Audio files", "*.wav *.flac *.ogg *.mp3 *.aiff *.aif *.m4a"),
                ("All files", "*"),
            ],
        )
        if not path:
            return

        self.path = path
        self.start_analysis(path, settings)

    def clear_results(self) -> None:
        self.timestamps = ()
        self.notes = []
        self.audio_summary.set("")
        self.table.clear()
        self.copy_button.configure(state="disabled")
        self.export_button.configure(state="disabled")

    def start_analysis(self, path: str, settings: AnalysisSettings) -> None:
        self.analysis_settings = settings
        self.filename.set(Path(path).name)
        self.clear_results()
        self.analysis = None
        self.choose_button.configure(state="disabled")
        self.update_button.configure(state="disabled")
        self.status.set("Analyzing audio… The first analysis may take a little longer.")
        self.progress.start(12)
        threading.Thread(target=self.analyze, args=(path, settings), daemon=True).start()

    def analyze(self, path: str, settings: AnalysisSettings) -> None:
        # Tk widgets are accessed only on the main thread.
        try:
            result = self.detector.detect(path, **settings.detector_kwargs())
        except Exception as error:
            self.results.put(error)
        else:
            self.results.put(result)

    def poll_results(self) -> None:
        try:
            result = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.progress.stop()
            self.choose_button.configure(state="normal")
            self.update_button.configure(state="normal")
            if isinstance(result, Exception):
                self.status.set("Analysis failed. Adjust the settings or choose another file.")
                messagebox.showerror(
                    "Audio analysis failed",
                    f"Could not read or analyze the selected audio.\n\n"
                    f"{type(result).__name__}: {result}",
                    parent=self.root,
                )
            else:
                self.analysis = result
                self.display_notes()
        self.poll_id = self.root.after(100, self.poll_results)

    def update_notes(self) -> None:
        if self.path is None:
            return
        try:
            settings = self.settings_panel.read_settings()
        except ValueError as error:
            messagebox.showerror("Invalid settings", str(error), parent=self.root)
            return
        self.start_analysis(self.path, settings)

    def display_notes(self) -> None:
        if self.analysis is None:
            return
        debug_log = [f"Audio file: {self.path}", f"Analysis settings: {self.analysis_settings!r}",
                     f"Analysis: {self.analysis!r}"]
        try:
            settings = self.analysis_settings
            timestamps = tuple(
                t for t in self.analysis.timestamps
                if t < round(self.analysis.duration * 1_000_000)
            )
            notes = note_values(timestamps, settings.bpm, settings.denominators, settings.offset_ms,
                                debug_log=debug_log)
        except ValueError as error:
            self.clear_results()
            self.status.set("Could not calculate note values.")
            debug_log.append(f"{type(error).__name__}: {error}")
            self.show_note_error(str(error), "\n".join(debug_log) + "\n")
            return
        self.notes = notes
        self.timestamps = tuple(t for t in self.analysis.timestamps
                                if settings.offset_ms * 1_000 <= t < round(self.analysis.duration * 1_000_000))
        self.table.show_notes(self.timestamps, notes)
        self.copy_button.configure(state="normal" if notes else "disabled")
        self.export_button.configure(state="normal" if notes else "disabled")
        self.audio_summary.set(f"{len(notes)} note values · Audio duration: {format_time(round(self.analysis.duration * 1_000_000))}")
        self.status.set("Ready.")

    def show_note_error(self, message: str, log: str) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Could not calculate note values")
        dialog.transient(self.root)
        content = ttk.Frame(dialog, padding=20)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text=message, wraplength=460).pack(anchor="w")
        controls = ttk.Frame(content)
        controls.pack(fill="x", pady=(16, 0))
        ttk.Button(controls, text="Export logs",
                   command=lambda: self.export_note_logs(log, dialog)).pack(side="left")
        close_button = ttk.Button(controls, text="OK", command=dialog.destroy)
        close_button.pack(side="right", padx=(16, 0))
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.bind("<Return>", lambda event: dialog.destroy())
        dialog.grab_set()
        close_button.focus_set()
        self.root.wait_window(dialog)

    def export_note_logs(self, log: str, parent: tk.Misc) -> None:
        audio_path = Path(self.path) if self.path else Path("audio")
        path = filedialog.asksaveasfilename(
            parent=parent,
            title="Export note value logs",
            initialdir=str(audio_path.parent),
            initialfile=f"{audio_path.stem}_note_values.log",
            defaultextension=".log",
            filetypes=[("Log files", "*.log"), ("All files", "*")],
        )
        if not path:
            return
        try:
            Path(path).write_text(log, encoding="utf-8")
        except OSError as error:
            messagebox.showerror("Export failed", str(error), parent=parent)
            return
        self.status.set(f"Exported note value logs to {Path(path).name}.")

    def output_indices(self) -> list[int]:
        if self.only_selected.get():
            indices = self.table.selected_indices()
            if not indices:
                self.status.set("Select at least one line first.")
            return indices
        return list(range(len(self.notes)))

    def copy_timestamps(self) -> None:
        indices = self.output_indices()
        if not indices:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(
            f"{self.notes[i].numerator}/{self.notes[i].denominator}" for i in indices
        ))
        self.status.set(f"Copied {len(indices)} note values.")

    def export_csv(self) -> None:
        if self.path is None or not self.notes:
            return
        indices = self.output_indices()
        if not indices:
            return
        audio_path = Path(self.path)
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export note values",
            initialdir=str(audio_path.parent),
            initialfile=f"{audio_path.stem}_notes.csv",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*")],
        )
        if not path:
            return
        try:
            positions = beat_positions(self.notes)
            export_notes_csv(path, [self.timestamps[i] for i in indices],
                             [self.notes[i] for i in indices],
                             excel_compatible=self.excel_compatible.get(),
                             positions=[positions[i] for i in indices])
        except OSError as error:
            messagebox.showerror("Export failed", str(error), parent=self.root)
            return
        self.status.set(f"Exported {len(indices)} note values to {Path(path).name}.")

    def close(self) -> None:
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
