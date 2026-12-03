# Rhythm

Rhythm is a desktop app that detects audio onsets and converts their timing to note values.

## Run

1. Install Python 3.12 or newer with Tkinter support, and install [uv](https://docs.astral.sh/uv/getting-started/installation/). On Linux, you may need your distribution's `python3-tk` package. On Windows, enable Tcl/Tk in the Python installer.
2. Open a terminal in the cloned project folder and run:

   ```bash
   uv run rhythm
   ```

   uv installs the project and its dependencies automatically. You can also launch it with `uv run python -m rhythm`.
3. Enter the BPM and offset, choose note denominators, and select an audio file. Use **Update notes** after changing settings and **Copy note values** to copy the results.

WAV, FLAC, OGG, and MP3 are typical inputs. Some other formats may require FFmpeg.

Hop length is entered as a fraction of a beat, with its duration shown in milliseconds.

**Advanced options** accepts integer hop-frame counts for pre max, post max, pre avg, post avg, and wait; delta is unitless. Values are passed directly to librosa. Post max and post avg must be positive; pre windows and wait can be zero. Pre max, post max, and wait must be strictly less than the shortest selected note duration in hop frames.

Blank pre max and wait default to `min(round(30 / hop_ms), minimum_note_frames - 1)`. Blank post max, pre avg, post avg, and delta use librosa defaults. Turning advanced options off uses these same defaults.

Use **Update notes** to analyze again after changing settings.

## Development

Production code lives in `src/rhythm`. The `ui` package contains the app coordinator, settings panels, and results table. Settings parsing and timing calculations live in `settings.py`, independently of Tkinter.

Run the headless test suite from the project folder:

```bash
uv run python -m unittest discover -s tests -v
```
