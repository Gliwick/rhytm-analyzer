"""Tkinter interface for selecting audio and presenting onset timestamps."""

import math
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from onset import Analysis, OnsetDetector
from note_values import NoteValue, note_values


def format_time(microseconds: int) -> str:
    """Format microseconds as seconds, with minutes when needed."""
    seconds, milliseconds = divmod(round(microseconds / 1_000), 1_000)
    minutes, seconds = divmod(seconds, 60)
    if minutes:
        return f"{minutes}:{seconds:02d}.{milliseconds:03d}"
    return f"{seconds}.{milliseconds:03d}"


def calculated_wait_ms(bpm: float, denominators: tuple[int, ...]) -> float:
    """Calculate half the shortest selected note duration in milliseconds."""
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError("BPM must be a positive finite number.")
    if not denominators or any(d <= 0 for d in denominators):
        raise ValueError("Select at least one positive denominator.")
    return 60_000 / bpm / max(denominators) / 2


class OnsetApp:
    """Display results and run the supplied detector in a background thread."""

    def __init__(self, root: tk.Tk, detector: OnsetDetector) -> None:
        self.root = root
        self.detector = detector
        self.results: queue.Queue[Analysis | Exception] = queue.Queue()
        self.timestamps: tuple[int, ...] = ()
        self.analysis: Analysis | None = None
        self.path: str | None = None
        self.analysis_offset = 0.0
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

        settings = ttk.Frame(content)
        self.settings = settings
        settings.pack(fill="x", pady=(12, 0))
        ttk.Label(settings, text="BPM").grid(row=0, column=0, sticky="w")
        self.bpm = tk.StringVar(value="120")
        ttk.Entry(settings, textvariable=self.bpm, width=10).grid(row=0, column=1, padx=(6, 16))
        ttk.Label(settings, text="Offset (ms)").grid(row=0, column=2, sticky="w")
        self.offset = tk.StringVar(value="0")
        ttk.Entry(settings, textvariable=self.offset, width=10).grid(row=0, column=3, padx=6)
        ttk.Button(settings, text="Update notes", command=self.update_notes).grid(row=0, column=4, padx=10)
        ttk.Label(settings, text="Denominators").grid(row=1, column=0, sticky="w", pady=(10, 0))
        denominator_frame = ttk.Frame(settings)
        denominator_frame.grid(row=1, column=1, columnspan=4, sticky="w", pady=(10, 0))
        self.denominators = {}
        for denominator in (2, 3, 4, 5, 6, 8, 12, 16):
            selected = tk.BooleanVar(value=denominator == 12)
            self.denominators[denominator] = selected
            ttk.Checkbutton(denominator_frame, text=str(denominator), variable=selected).pack(side="left")

        self.advanced_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings, text="Advanced options", variable=self.advanced_enabled,
                        command=self.toggle_advanced).grid(row=2, column=0, columnspan=5, sticky="w", pady=(10, 0))
        self.advanced_frame = ttk.Frame(content)
        self.advanced_fields = {}
        self.calculate_wait = tk.BooleanVar(value=False)
        fields = (("hop_length_ms", "Hop length (ms)"), ("pre_max", "Pre max (ms)"),
                  ("post_max", "Post max (ms)"), ("pre_avg", "Pre avg (ms)"),
                  ("post_avg", "Post avg (ms)"), ("wait", "Wait (ms)"),
                  ("delta", "Delta"))
        for index, (name, label) in enumerate(fields):
            if name == "wait":
                row, column = 2, 0
            elif name == "delta":
                row, column = 1, 2
            else:
                row, column = divmod(index, 3)
            field = ttk.Frame(self.advanced_frame)
            field.grid(row=row, column=column, columnspan=3 if name == "wait" else 1,
                       sticky="w", padx=(0, 12), pady=(4, 0))
            ttk.Label(field, text=label).pack(side="left")
            variable = tk.StringVar()
            self.advanced_fields[name] = variable
            entry = ttk.Entry(field, textvariable=variable, width=7)
            entry.pack(side="left", padx=(5, 0))
            if name == "wait":
                self.wait_entry = entry
                ttk.Checkbutton(
                    field, text="Calculate based on minimum note value",
                    variable=self.calculate_wait, command=self.toggle_calculated_wait,
                ).pack(side="left", padx=(5, 0))
        ttk.Label(self.advanced_frame, text="Leave blank for librosa defaults.").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))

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

    def toggle_advanced(self) -> None:
        if self.advanced_enabled.get():
            self.advanced_frame.pack(fill="x", pady=(6, 0), after=self.settings)
        else:
            self.advanced_frame.pack_forget()

    def toggle_calculated_wait(self) -> None:
        self.wait_entry.configure(state="disabled" if self.calculate_wait.get() else "normal")

    def get_advanced_options(self) -> dict[str, float]:
        options = {}
        if self.advanced_enabled.get():
            for name, variable in self.advanced_fields.items():
                if name == "wait" and self.calculate_wait.get():
                    continue
                raw = variable.get().strip()
                if not raw:
                    continue
                try:
                    value = float(raw)
                except ValueError:
                    raise ValueError("Advanced values must be numbers.") from None
                if not math.isfinite(value) or value < 0 or (name == "hop_length_ms" and value == 0):
                    raise ValueError("Advanced values must be finite and non-negative; hop length must be positive.")
                options[name] = value
            if self.calculate_wait.get():
                try:
                    bpm = float(self.bpm.get())
                except ValueError:
                    raise ValueError("BPM must be a positive finite number.") from None
                denominators = tuple(d for d, selected in self.denominators.items() if selected.get())
                options["wait"] = calculated_wait_ms(bpm, denominators)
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

    def start_analysis(self, path: str, options: dict[str, float]) -> None:
        self.analysis_offset = options["offset_ms"]
        self.filename.set(Path(path).name)
        self.timestamps = ()
        self.analysis = None
        self.notes = []
        self.table.delete(*self.table.get_children())
        self.choose_button.configure(state="disabled")
        self.copy_button.configure(state="disabled")
        self.status.set("Analyzing audio… The first analysis may take a little longer.")
        self.progress.start(12)
        threading.Thread(target=self.analyze, args=(path, options), daemon=True).start()

    def analyze(self, path: str, options: dict[str, float]) -> None:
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
                self.update_notes()
        self.poll_id = self.root.after(100, self.poll_results)

    def update_notes(self) -> None:
        if self.analysis is None:
            return
        try:
            bpm = float(self.bpm.get())
            offset = self.get_offset()
            if offset != self.analysis_offset and self.path is not None:
                options = self.get_advanced_options()
                options["offset_ms"] = offset
                self.start_analysis(self.path, options)
                return
            denominators = tuple(d for d, selected in self.denominators.items() if selected.get())
            timestamps = tuple(
                t for t in self.analysis.timestamps
                if t < round(self.analysis.duration * 1_000_000)
            )
            notes = note_values(timestamps, bpm, denominators, offset)
        except ValueError as error:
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
        self.status.set(f"{len(notes)} note values · Audio duration: {format_time(round(self.analysis.duration * 1_000_000))}")

    def copy_timestamps(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(f"{note.numerator}/{note.denominator}" for note in self.notes))
        self.status.set(f"Copied {len(self.notes)} note values.")

    def close(self) -> None:
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
