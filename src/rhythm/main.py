"""Start the Rhythm desktop application."""

import tkinter as tk

from rhythm.onset import OnsetDetector
from rhythm.ui.app import OnsetApp


def main() -> None:
    root = tk.Tk()
    OnsetApp(root, OnsetDetector())
    root.mainloop()


if __name__ == "__main__":
    main()
