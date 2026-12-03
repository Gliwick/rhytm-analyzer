"""Tests for converting onset timestamps to note values."""

import unittest

from rhythm.note_values import NoteValue, note_values, possible_note_values


class PossibleNoteValuesTests(unittest.TestCase):
    def test_fractions_are_sorted_reduced_and_deduplicated(self):
        self.assertEqual(
            possible_note_values(120, (2, 4)),
            [
                NoteValue(1, 4, 125_000),
                NoteValue(1, 2, 250_000),
                NoteValue(3, 4, 375_000),
                NoteValue(1, 1, 500_000),
                NoteValue(5, 4, 625_000),
                NoteValue(3, 2, 750_000),
                NoteValue(7, 4, 875_000),
                NoteValue(2, 1, 1_000_000),
            ],
        )

    def test_tempo_changes_durations(self):
        self.assertEqual(possible_note_values(60, (2,))[0], NoteValue(1, 2, 500_000))
        self.assertEqual(possible_note_values(120, (2,))[0], NoteValue(1, 2, 250_000))

    def test_durations_are_rounded_to_integer_microseconds(self):
        values = possible_note_values(137, (2,))
        self.assertEqual(values[0].microseconds, 218_978)
        self.assertTrue(all(type(value.microseconds) is int for value in values))

    def test_invalid_bpm(self):
        for bpm in (0, -1, float("nan"), float("inf"), float("-inf")):
            with self.subTest(bpm=bpm), self.assertRaises(ValueError):
                possible_note_values(bpm, (2,))

    def test_invalid_denominators(self):
        for denominators in ((), (0,), (-2,), (2, 0)):
            with self.subTest(denominators=denominators), self.assertRaises(ValueError):
                possible_note_values(120, denominators)


class NoteValuesTests(unittest.TestCase):
    def test_debug_log_keeps_all_inputs_and_partial_results_on_failure(self):
        log = []
        with self.assertRaisesRegex(ValueError, "rounds to zero"):
            note_values([0, 125_001, 374_999, 900_000], 120, (2,), debug_log=log)
        text = "\n".join(log)
        self.assertIn("timestamps_us=[0, 125001, 374999, 900000]", text)
        self.assertIn("bpm=120, denominators=(2,), offset_ms=0", text)
        self.assertIn("possible_note_values=[NoteValue", text)
        self.assertIn("note_index=2, onset_us=374999, accumulated_beats=1/2", text)
        self.assertIn("corrected_duration_us=124999.0", text)
        self.assertIn("chosen_fraction=0", text)
        self.assertIn("completed_note_values=[NoteValue(numerator=1, denominator=2, microseconds=250000)]", text)

    def test_debug_log_includes_all_successful_values(self):
        log = []
        notes = note_values([0, 250_000, 1_500_000], 120, (2,), debug_log=log)
        self.assertEqual(log[-1], f"note_values result={notes!r}")
        self.assertEqual(notes, [NoteValue(1, 2, 250_000), NoteValue(5, 2, 1_250_000)])

    def test_empty_or_single_onset_has_no_duration(self):
        for timestamps in ([], [100_000]):
            with self.subTest(timestamps=timestamps):
                self.assertEqual(note_values(timestamps, 120, (2,)), [])

    def test_matches_consecutive_durations_and_excludes_last_onset(self):
        self.assertEqual(
            note_values([0, 250_000, 750_000], 120, (2,)),
            [NoteValue(1, 2, 250_000), NoteValue(1, 1, 500_000)],
        )

    def test_chooses_nearest_and_shorter_value_on_tie(self):
        for duration, expected in (
            (125_001, NoteValue(1, 2, 250_000)),
            (300_000, NoteValue(1, 2, 250_000)),
            (375_000, NoteValue(1, 2, 250_000)),
            (400_000, NoteValue(1, 1, 500_000)),
        ):
            with self.subTest(duration=duration):
                self.assertEqual(note_values([0, duration], 120, (2,)), [expected])

    def test_rejects_duration_that_rounds_to_zero(self):
        for duration in (0, 124_999, 125_000):
            with self.subTest(duration=duration), self.assertRaisesRegex(ValueError, "rounds to zero"):
                note_values([0, duration], 120, (2,))

    def test_checks_duration_after_accumulated_error_correction(self):
        with self.assertRaisesRegex(ValueError, "rounds to zero"):
            note_values([0, 125_001, 374_999], 120, (2,))

    def test_two_beats_and_longer_durations(self):
        for duration, expected in (
            (1_000_000, NoteValue(2, 1, 1_000_000)),
            (1_250_000, NoteValue(5, 2, 1_250_000)),
            (1_900_000, NoteValue(4, 1, 2_000_000)),
            (2_000_000, NoteValue(4, 1, 2_000_000)),
            (3_300_000, NoteValue(13, 2, 3_250_000)),
        ):
            with self.subTest(duration=duration):
                self.assertEqual(note_values([0, duration], 120, (2,)), [expected])

    def test_offset_in_milliseconds_filters_earlier_onsets(self):
        timestamps = [0, 250_000, 750_000, 1_000_000]
        self.assertEqual(
            note_values(timestamps, 120, (2,), offset_ms=250),
            [NoteValue(1, 1, 500_000), NoteValue(1, 2, 250_000)],
        )
        self.assertEqual(note_values(timestamps, 120, (2,), offset_ms=1001), [])

    def test_accumulated_rounding_error_is_corrected(self):
        for interval in (300_000, 450_000):
            with self.subTest(interval=interval):
                notes = note_values([i * interval for i in range(11)], 120, (2,))
                self.assertEqual(len(notes), 10)
                self.assertEqual(sum(note.microseconds for note in notes), 10 * interval)

    def test_accumulation_does_not_round_each_note_to_microseconds(self):
        beat_us = 60_000_000 / 137
        timestamps = [round(i * beat_us / 2) for i in range(101)]
        # Just below the midpoint between a half-beat and a full beat.
        timestamps.append(round(50 * beat_us + 0.75 * beat_us - 3))
        notes = note_values(timestamps, 137, (2,))
        self.assertEqual((notes[-1].numerator, notes[-1].denominator), (1, 2))

    def test_accumulation_starts_at_first_retained_onset(self):
        notes = note_values([0, 900_000, 1_200_000, 1_500_000, 1_800_000],
                            120, (2,), offset_ms=800)
        self.assertEqual([note.microseconds for note in notes],
                         [250_000, 250_000, 500_000])

    def test_accumulation_includes_long_notes_and_exact_two_beat_portions(self):
        notes = note_values([0, 2_000_000, 5_300_000, 5_600_000, 5_900_000],
                            120, (2,))
        self.assertEqual([note.microseconds for note in notes],
                         [2_000_000, 3_250_000, 250_000, 500_000])

    def test_crossing_beat_combines_remaining_beat_and_allowed_fraction(self):
        notes = note_values([0, 166_667, 625_000, 1_625_000], 120, (3, 4))
        self.assertEqual([(note.numerator, note.denominator) for note in notes],
                         [(1, 3), (11, 12), (2, 1)])
        self.assertEqual([note.microseconds for note in notes],
                         [166_667, 458_333, 1_000_000])

    def test_combined_note_can_have_denominator_above_allowed_maximum(self):
        notes = note_values([0, 250_000, 666_667, 833_333], 120, (2, 3))
        self.assertEqual([(note.numerator, note.denominator) for note in notes],
                         [(1, 2), (5, 6), (1, 3)])

    def test_note_can_end_at_next_beat(self):
        notes = note_values([0, 166_667, 500_000], 120, (3, 4))
        self.assertEqual((notes[-1].numerator, notes[-1].denominator), (2, 3))

    def test_invalid_offset(self):
        for offset in (-1, float("nan"), float("inf"), float("-inf")):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                note_values([0, 250_000], 120, (2,), offset)


if __name__ == "__main__":
    unittest.main()
