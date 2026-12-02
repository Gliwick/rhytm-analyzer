"""Tkinter interface for selecting audio and presenting onset timestamps."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from analysis import Analysis, OnsetDetector


class OnsetApp:
    """Display results and run the supplied detector in a background thread."""

    def __init__(self, root: tk.Tk, detector: OnsetDetector) -> None:
        self.root = root
        self.detector = detector
        self.results: queue.Queue[Analysis | Exception] = queue.Queue()
        self.timestamps: tuple[int, ...] = ()
        root.title("Rhythm — onset timestamps")
        root.geometry("620x560")
        root.minsize(440, 360)

        content = ttk.Frame(root, padding=20)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Onset timestamps", font=("", 20, "bold")).pack(
            anchor="w"
        )
        ttk.Label(
            content, text="Choose an audio file to detect the start of each sound."
        ).pack(anchor="w", pady=(6, 16))

        controls = ttk.Frame(content)
        controls.pack(fill="x")
        self.choose_button = ttk.Button(
            controls, text="Select audio file…", command=self.choose_file
        )
        self.choose_button.pack(side="left")
        self.copy_button = ttk.Button(
            controls, text="Copy timestamps", command=self.copy_timestamps,
            state="disabled",
        )
        self.copy_button.pack(side="right")

        self.filename = tk.StringVar(value="No file selected")
        filename_label = ttk.Label(content, textvariable=self.filename, wraplength=570)
        filename_label.pack(fill="x", pady=(12, 8))
        filename_label.bind(
            "<Configure>", lambda event: filename_label.configure(wraplength=event.width)
        )

        table_frame = ttk.Frame(content)
        table_frame.pack(fill="both", expand=True)
        self.table = ttk.Treeview(
            table_frame, columns=("number", "milliseconds"), show="headings",
            selectmode="extended",
        )
        self.table.heading("number", text="Onset")
        self.table.heading("milliseconds", text="Timestamp (milliseconds)")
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

    def choose_file(self) -> None:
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

        self.filename.set(Path(path).name)
        self.timestamps = ()
        self.table.delete(*self.table.get_children())
        self.choose_button.configure(state="disabled")
        self.copy_button.configure(state="disabled")
        self.status.set("Analyzing audio… The first analysis may take a little longer.")
        self.progress.start(12)
        threading.Thread(target=self.analyze, args=(path,), daemon=True).start()

    def analyze(self, path: str) -> None:
        # Tk widgets are accessed only on the main thread.
        try:
            result = self.detector.detect(path)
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
                self.timestamps = result.timestamps
                for number, timestamp in enumerate(self.timestamps, start=1):
                    self.table.insert("", "end", values=(number, f"{timestamp / 1_000:.3f}"))
                if self.timestamps:
                    self.copy_button.configure(state="normal")
                    self.status.set(
                        f"{len(self.timestamps)} onsets detected · "
                        f"Audio duration: {result.duration:.2f} seconds"
                    )
                else:
                    self.status.set(
                        f"No onsets detected · Audio duration: {result.duration:.2f} seconds"
                    )
        self.poll_id = self.root.after(100, self.poll_results)

    def copy_timestamps(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(
            "\n".join(f"{timestamp / 1_000:.3f}" for timestamp in self.timestamps)
        )
        self.status.set(f"Copied {len(self.timestamps)} timestamps in milliseconds.")

    def close(self) -> None:
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
