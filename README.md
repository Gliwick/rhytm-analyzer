# Rhythm

Rhythm is a small desktop app that uses librosa to find audio onsets (the
beginnings of sound events) and display their timestamps in milliseconds.

With uv installed, run this command from the project directory on either Linux or Windows:

```text
uv run main.py
```

Enter the BPM and an offset in milliseconds, and choose one or more
**Denominators**. Select **Select audio file…** to analyze a recording. The app
lists onset timestamps and their nearest note values as fractions of a beat.
Use **Update notes** after changing settings, or **Copy note values** to copy the
fractions, one per line.

The offset is an analysis start time measured from the file's beginning; earlier
onsets are excluded. Since the detector provides onsets but not sound endings,
each duration runs to the next onset. The final onset has no following onset
and is excluded from the output. For durations longer than two beats, the remainder after dividing by two beats
is matched and then added to the complete two-beat portions. Exact multiples
of two beats remain exact. Fractions are reduced and duplicate values are
removed. For a tie, the shorter value is selected.

The audio detector lives in `analysis.py`; `note_values.py` independently
converts onset timestamps in microseconds to note values.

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
