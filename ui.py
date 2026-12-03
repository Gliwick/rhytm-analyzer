"""Tkinter interface for selecting audio and presenting onset timestamps."""

import math
import queue
import threading
from fractions import Fraction
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from onset import Analysis, OnsetDetector
from note_values import NoteValue, note_values
from csv_export import export_notes_csv, format_time


def hop_length_ms(numerator: str, denominator: str, bpm: float,
                  denominators: tuple[int, ...]) -> float:
    """Validate a fraction of a beat and convert it to milliseconds."""
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError("BPM must be a positive finite number.")
    if not denominators or any(d <= 0 for d in denominators):
        raise ValueError("Select at least one positive denominator.")
    if not numerator.strip() or not denominator.strip():
        raise ValueError("Hop length is required; enter both a numerator and denominator.")
    try:
        n, d = int(numerator), int(denominator)
        if n <= 0 or d <= 0:
            raise ValueError
        value = Fraction(n, d)
    except ValueError:
        raise ValueError("Hop length must have a positive integer numerator and denominator.") from None
    default = Fraction(1, math.lcm(*denominators))
    if (default / value).denominator != 1:
        raise ValueError(
            f"Maximum allowed hop length: {default.numerator}/{default.denominator} beats "
            f"({float(default) * (60_000 / bpm):g} ms). "
            "The default hop length must be a multiple of the entered hop length."
        )
    result = float(value) * (60_000 / bpm)
    if not math.isfinite(result) or result <= 0:
        raise ValueError("Hop length is too small or too large to represent.")
    return result


class OnsetApp:
    """Display results and run the supplied detector in a background thread."""

    def __init__(self, root: tk.Tk, detector: OnsetDetector) -> None:
        self.root = root
        self.detector = detector
        self.results: queue.Queue[Analysis | Exception] = queue.Queue()
        self.timestamps: tuple[int, ...] = ()
        self.analysis: Analysis | None = None
        self.path: str | None = None
        self.notes: list[NoteValue] = []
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
        self.copy_button = ttk.Button(
            controls, text="Copy note values", command=self.copy_timestamps,
            state="disabled",
        )
        self.copy_button.pack(side="right")
        self.export_button = ttk.Button(
            controls, text="Export CSV…", command=self.export_csv,
            state="disabled",
        )
        self.export_button.pack(side="right", padx=(0, 8))

        self.excel_compatible = tk.BooleanVar(value=True)
        ttk.Checkbutton(content, text="Excel-compatible CSV", variable=self.excel_compatible).pack(
            anchor="e", pady=(6, 0)
        )

        settings = ttk.Frame(content)
        self.settings = settings
        settings.pack(fill="x", pady=(12, 0))
        ttk.Label(settings, text="BPM").grid(row=0, column=0, sticky="w")
        self.bpm = tk.StringVar(value="120")
        ttk.Entry(settings, textvariable=self.bpm, width=10).grid(row=0, column=1, padx=(6, 16))
        ttk.Label(settings, text="Offset (ms)").grid(row=0, column=2, sticky="w")
        self.offset = tk.StringVar(value="0")
        ttk.Entry(settings, textvariable=self.offset, width=10).grid(row=0, column=3, padx=6)
        self.update_button = ttk.Button(settings, text="Update notes", command=self.update_notes)
        self.update_button.grid(row=0, column=4, padx=10)
        ttk.Label(settings, text="Denominators").grid(row=1, column=0, sticky="w", pady=(10, 0))
        denominator_frame = ttk.Frame(settings)
        denominator_frame.grid(row=1, column=1, columnspan=4, sticky="w", pady=(10, 0))
        self.denominators = {}
        for denominator in (2, 3, 4, 5, 6, 8, 12, 16):
            selected = tk.BooleanVar(value=denominator == 12)
            self.denominators[denominator] = selected
            ttk.Checkbutton(denominator_frame, text=str(denominator), variable=selected).pack(side="left")

        self.hop_numerator = tk.StringVar(value="1")
        self.hop_denominator = tk.StringVar(value="12")
        self._default_hop = ("1", "12")
        for selected in self.denominators.values():
            selected.trace_add("write", self.update_default_hop)

        hop_field = ttk.Frame(settings)
        hop_field.grid(row=2, column=0, columnspan=5, sticky="w", pady=(10, 0))
        ttk.Label(hop_field, text="Hop length (beats)").pack(side="left")
        ttk.Entry(hop_field, textvariable=self.hop_numerator, width=4).pack(side="left", padx=(5, 0))
        ttk.Label(hop_field, text="/").pack(side="left")
        ttk.Entry(hop_field, textvariable=self.hop_denominator, width=5).pack(side="left")
        self.hop_ms_display = tk.StringVar()
        ttk.Label(hop_field, textvariable=self.hop_ms_display).pack(side="left", padx=(8, 0))
        for variable in (self.bpm, self.hop_numerator, self.hop_denominator,
                         *self.denominators.values()):
            variable.trace_add("write", self.update_hop_ms_display)
        self.update_hop_ms_display()

        self.advanced_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings, text="Advanced options", variable=self.advanced_enabled,
                        command=self.toggle_advanced).grid(row=3, column=0, columnspan=5, sticky="w", pady=(10, 0))
        self.advanced_frame = ttk.Frame(content)
        self.advanced_fields = {}
        self.advanced_ms_displays = {}
        fields = (("pre_max", "Pre max (frames)"),
                  ("post_max", "Post max (frames)"), ("pre_avg", "Pre avg (frames)"),
                  ("post_avg", "Post avg (frames)"), ("delta", "Delta"),
                  ("wait", "Wait (frames)"))
        for index, (name, label) in enumerate(fields):
            row, column = divmod(index, 2) if index < 4 else (index - 2, 0)
            field = ttk.Frame(self.advanced_frame)
            field.grid(row=row, column=column, columnspan=2 if name == "wait" else 1,
                       sticky="w", padx=(0, 12), pady=(4, 0))
            ttk.Label(field, text=label).pack(side="left")
            variable = tk.StringVar()
            self.advanced_fields[name] = variable
            entry = ttk.Entry(field, textvariable=variable, width=7)
            entry.pack(side="left", padx=(5, 0))
            if name != "delta":
                display = tk.StringVar()
                self.advanced_ms_displays[name] = display
                ttk.Label(field, textvariable=display).pack(side="left", padx=(5, 0))
        ttk.Label(self.advanced_frame, wraplength=620, text="Blank pre max and wait use frames nearest 30 ms, capped at minimum note frames minus one. Other blanks use librosa defaults.").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        for variable in (self.bpm, self.hop_numerator, self.hop_denominator,
                         *self.denominators.values(),
                         *self.advanced_fields.values()):
            variable.trace_add("write", self.update_advanced_ms_displays)
        self.update_advanced_ms_displays()

        self.filename = tk.StringVar(value="No file selected")
        filename_label = ttk.Label(content, textvariable=self.filename, wraplength=570)
        filename_label.pack(fill="x", pady=(12, 8))
        filename_label.bind(
            "<Configure>", lambda event: filename_label.configure(wraplength=event.width)
        )

        table_frame = ttk.Frame(content)
        table_frame.pack(fill="both", expand=True)
        self.table = ttk.Treeview(
            table_frame, columns=("number", "milliseconds", "note"), show="headings",
            selectmode="extended",
        )
        self.table.heading("number", text="Onset")
        self.table.heading("milliseconds", text="Timestamp ([m:]ss.mmm)")
        self.table.heading("note", text="Note value (beats)")
        self.table.column("note", width=150, anchor="center")
        self.table.column("number", width=90, stretch=False, anchor="center")
        self.table.column("milliseconds", width=320, anchor="center")
        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.progress = ttk.Progressbar(content, mode="indeterminate")
        self.progress.pack(fill="x", pady=(12, 8))
        self.status = tk.StringVar(value="Ready. Timestamps are measured from the file's start.")
        status_label = ttk.Label(content, textvariable=self.status, wraplength=570)
        status_label.pack(fill="x")
        status_label.bind(
            "<Configure>", lambda event: status_label.configure(wraplength=event.width)
        )
        self.poll_id = root.after(100, self.poll_results)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def update_default_hop(self, *_args: object) -> None:
        selected = tuple(d for d, variable in self.denominators.items() if variable.get())
        current = (self.hop_numerator.get(), self.hop_denominator.get())
        new_default = ("1", str(math.lcm(*selected))) if selected else ("", "")
        if current == self._default_hop:
            self.hop_numerator.set(new_default[0])
            self.hop_denominator.set(new_default[1])
        self._default_hop = new_default

    def toggle_advanced(self) -> None:
        if self.advanced_enabled.get():
            self.advanced_frame.pack(fill="x", pady=(6, 0), after=self.settings)
        else:
            self.advanced_frame.pack_forget()

    def update_hop_ms_display(self, *_args: object) -> None:
        try:
            denominators = tuple(d for d, variable in self.denominators.items() if variable.get())
            value = hop_length_ms(self.hop_numerator.get(), self.hop_denominator.get(),
                                  float(self.bpm.get()), denominators)
        except ValueError:
            self.hop_ms_display.set("— ms")
        else:
            self.hop_ms_display.set(f"{value:.3f} ms")

    def get_frame_timing(self) -> tuple[float, int, int]:
        """Return hop milliseconds, minimum note frames, and default frames."""
        try:
            bpm = float(self.bpm.get())
        except ValueError:
            raise ValueError("BPM must be a positive finite number.") from None
        denominators = tuple(d for d, selected in self.denominators.items() if selected.get())
        hop_ms = hop_length_ms(
            self.hop_numerator.get(), self.hop_denominator.get(), bpm, denominators)
        hop_beats = Fraction(int(self.hop_numerator.get()), int(self.hop_denominator.get()))
        # Exact beat fractions avoid rounding an integral frame count down by one.
        min_note_frames = int(Fraction(1, max(denominators)) / hop_beats)
        default_frames = min(round(30 / hop_ms), min_note_frames - 1)
        return hop_ms, min_note_frames, default_frames

    def update_advanced_ms_displays(self, *_args: object) -> None:
        try:
            hop_ms, _, default_frames = self.get_frame_timing()
        except ValueError:
            for display in self.advanced_ms_displays.values():
                display.set("— ms")
            return
        for name, display in self.advanced_ms_displays.items():
            raw = self.advanced_fields[name].get().strip()
            prefix = ""
            try:
                if raw:
                    frames = int(raw)
                    if frames < 0 or (name.startswith("post") and frames == 0):
                        raise ValueError
                elif name in {"pre_max", "wait"}:
                    frames = default_frames
                else:
                    # Librosa defaults expressed using the selected nominal hop.
                    frames = 1 if name == "post_max" else math.floor(100 / hop_ms)
                    if name == "post_avg":
                        frames += 1
                    prefix = "≈ "
                display.set(f"{prefix}{frames * hop_ms:.3f} ms")
            except ValueError:
                display.set("— ms")

    def get_advanced_options(self) -> dict[str, float | int]:
        hop_ms, min_note_frames, default_frames = self.get_frame_timing()
        options: dict[str, float | int] = {"hop_length_ms": hop_ms}
        options["pre_max"] = default_frames
        options["wait"] = default_frames
        if self.advanced_enabled.get():
            for name, variable in self.advanced_fields.items():
                raw = variable.get().strip()
                if not raw:
                    continue
                try:
                    value = float(raw) if name == "delta" else int(raw)
                except ValueError:
                    if name != "delta":
                        raise ValueError("Time windows and wait must be integer hop frames.") from None
                    raise ValueError("Delta must be a number.") from None
                if not math.isfinite(value) or value < 0:
                    raise ValueError("Advanced values must be finite and non-negative.")
                if name in {"post_max", "post_avg"} and value == 0:
                    raise ValueError(f"{name.replace('_', ' ').capitalize()} must be positive.")
                if name in {"pre_max", "post_max", "wait"} and value >= min_note_frames:
                    raise ValueError(f"{name.replace('_', ' ').capitalize()} must be less than "
                                     f"{min_note_frames} hop frames (the minimum note duration). "
                                     f"Maximum allowed: {min_note_frames - 1} hop frames "
                                     f"({(min_note_frames - 1) * hop_ms:g} ms).")
                options[name] = value
        return options

    def choose_file(self) -> None:
        try:
            options = self.get_advanced_options()
            options["offset_ms"] = self.get_offset()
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
        self.start_analysis(path, options)

    def get_offset(self) -> float:
        try:
            offset = float(self.offset.get())
        except ValueError:
            raise ValueError("Offset must be a non-negative finite number of milliseconds.") from None
        if not math.isfinite(offset) or offset < 0:
            raise ValueError("Offset must be a non-negative finite number of milliseconds.")
        return offset

    def clear_results(self) -> None:
        self.timestamps = ()
        self.notes = []
        self.table.delete(*self.table.get_children())
        self.copy_button.configure(state="disabled")
        self.export_button.configure(state="disabled")

    def start_analysis(self, path: str, options: dict[str, float | int]) -> None:
        self.analysis_settings = (float(self.bpm.get()),
                                  tuple(d for d, selected in self.denominators.items() if selected.get()),
                                  options["offset_ms"])
        self.filename.set(Path(path).name)
        self.clear_results()
        self.analysis = None
        self.choose_button.configure(state="disabled")
        self.update_button.configure(state="disabled")
        self.status.set("Analyzing audio… The first analysis may take a little longer.")
        self.progress.start(12)
        threading.Thread(target=self.analyze, args=(path, options), daemon=True).start()

    def analyze(self, path: str, options: dict[str, float | int]) -> None:
        # Tk widgets are accessed only on the main thread.
        try:
            result = self.detector.detect(path, **options)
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
                self.status.set("Could not analyze this file. Choose another audio file.")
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
            options = self.get_advanced_options()
            options["offset_ms"] = self.get_offset()
        except ValueError as error:
            messagebox.showerror("Invalid settings", str(error), parent=self.root)
            return
        self.start_analysis(self.path, options)

    def display_notes(self) -> None:
        if self.analysis is None:
            return
        try:
            bpm, denominators, offset = self.analysis_settings
            timestamps = tuple(
                t for t in self.analysis.timestamps
                if t < round(self.analysis.duration * 1_000_000)
            )
            notes = note_values(timestamps, bpm, denominators, offset)
        except ValueError as error:
            self.clear_results()
            self.status.set("Could not calculate note values.")
            messagebox.showerror("Invalid settings", str(error), parent=self.root)
            return
        self.notes = notes
        self.timestamps = tuple(t for t in self.analysis.timestamps
                                if offset * 1_000 <= t < round(self.analysis.duration * 1_000_000))
        self.table.delete(*self.table.get_children())
        for number, (timestamp, note) in enumerate(zip(self.timestamps, notes), start=1):
            self.table.insert("", "end", values=(number, format_time(timestamp),
                                                 f"{note.numerator}/{note.denominator}"))
        self.copy_button.configure(state="normal" if notes else "disabled")
        self.export_button.configure(state="normal" if notes else "disabled")
        self.status.set(f"{len(notes)} note values · Audio duration: {format_time(round(self.analysis.duration * 1_000_000))}")

    def copy_timestamps(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(f"{note.numerator}/{note.denominator}" for note in self.notes))
        self.status.set(f"Copied {len(self.notes)} note values.")

    def export_csv(self) -> None:
        if self.path is None or not self.notes:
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
            export_notes_csv(path, self.timestamps, self.notes,
                             excel_compatible=self.excel_compatible.get())
        except OSError as error:
            messagebox.showerror("Export failed", str(error), parent=self.root)
            return
        self.status.set(f"Exported {len(self.notes)} note values to {Path(path).name}.")

    def close(self) -> None:
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
