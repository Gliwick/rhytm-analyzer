# Rhythm

Rhythm is a desktop app that detects audio onsets and converts their timing to note values.

## Run

1. Install Python 3.12 or newer with Tkinter support, and install [uv](https://docs.astral.sh/uv/getting-started/installation/). On Linux, you may need your distribution's `python3-tk` package. On Windows, enable Tcl/Tk in the Python installer.
2. Open a terminal in the cloned project folder and run:

   ```bash
   uv run main.py
   ```

   uv installs the project dependencies automatically.
3. Enter the BPM and offset, choose note denominators, and select an audio file. Use **Update notes** after changing settings and **Copy note values** to copy the results.

WAV, FLAC, OGG, and MP3 are typical inputs. Some other formats may require FFmpeg.

**Advanced options** lets you set the hop length and onset peak-picking parameters before selecting a file. Leave a field blank to use librosa's default. Time values are in milliseconds; delta is unitless. Time windows are rounded down to whole frames, and the post windows include the current frame. Turn the toggle off to use defaults for all advanced options.

Enable **Calculate based on minimum note value** to set wait to half the shortest selected note duration: one beat divided by the largest selected denominator, then divided by two. The current BPM and denominators are used when selecting an audio file; reselect the file to analyze again after changing them.
