# Rhythm

Rhythm is a small desktop app that uses librosa to find audio onsets (the
beginnings of sound events) and display their timestamps in milliseconds.

With uv installed, run this command from the project directory on either Linux or Windows:

```text
uv run main.py
```

Select **Select audio file…** and choose a recording. The app analyzes it in the
background and lists the detected onset times from the beginning of the file.
Use **Copy timestamps** to copy the full list in milliseconds, one timestamp per
line. Milliseconds are displayed with three decimal places. The analysis layer
returns onset timestamps as integer microseconds, rounded to the nearest
microsecond; audio duration remains in seconds.

The project requires Python 3.12 or newer with Tkinter support. `uv run` installs
the project's Python dependencies automatically. On Linux, install your
distribution's Tkinter package (such as `python-tk` or `python3-tk`) and use a
Python interpreter that includes it. On Windows, enable Tcl/Tk when installing
Python. You can check the interpreter with `uv run python -m tkinter`.

WAV, FLAC, OGG, and MP3 are typical inputs. Other formats depend on the audio
decoders available on your system; some may require FFmpeg.

Detection uses `librosa.onset.onset_strength` and `librosa.onset.onset_detect`
with `units="time"`, following the
[librosa onset tutorial](https://librosa.org/doc/1.0.1/auto_tutorials/01-intro/05-onsets.html).
Audio is mixed to mono and resampled to 22,050 Hz for analysis, with a hop length
of 512 samples (roughly 23 ms between analysis frames). Displayed decimal places
do not imply sub-frame timing accuracy. Onsets are estimates, and sustained
sounds or silence may produce no detections.
