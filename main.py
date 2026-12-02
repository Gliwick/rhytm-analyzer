"""Start the Rhythm desktop application."""

import tkinter as tk

from analysis import OnsetDetector
from ui import OnsetApp


def main() -> None:
    root = tk.Tk()
    OnsetApp(root, OnsetDetector())
    root.mainloop()


if __name__ == "__main__":
    main()
