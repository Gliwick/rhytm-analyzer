"""Tests for converting onset timestamps to note values."""

import unittest

from fractions import Fraction

from rhythm.note_values import beat_positions, note_values, possible_note_values


class BeatPositionsTests(unittest.TestCase):
    def test_accumulates_exact_intervals_from_zero(self):
        self.assertEqual(
            beat_positions([Fraction(1, 3), Fraction(0), Fraction(1, 2), Fraction(2)]),
            [Fraction(0), Fraction(1, 3), Fraction(1, 3), Fraction(5, 6)],
        )

    def test_empty_intervals_have_no_positions(self):
        self.assertEqual(beat_positions([]), [])


class PossibleNoteValuesTests(unittest.TestCase):
    def test_fractions_are_sorted_reduced_and_deduplicated(self):
        self.assertEqual(
            possible_note_values(120, (2, 4)),
            [
                Fraction(1, 4),
                Fraction(1, 2),
                Fraction(3, 4),
                Fraction(1, 1),
                Fraction(5, 4),
                Fraction(3, 2),
                Fraction(7, 4),
                Fraction(2, 1),
            ],
        )

    def test_beat_fractions_are_independent_of_tempo(self):
        self.assertEqual(possible_note_values(60, (2,)), possible_note_values(120, (2,)))

    def test_invalid_bpm(self):
        for bpm in (0, -1, float("nan"), float("inf"), float("-inf")):
            with self.subTest(bpm=bpm), self.assertRaises(ValueError):
                possible_note_values(bpm, (2,))

    def test_invalid_denominators(self):
        for denominators in ((), (0,), (-2,), (2, 0)):
            with self.subTest(denominators=denominators), self.assertRaises(ValueError):
                possible_note_values(120, denominators)


class NoteValuesTests(unittest.TestCase):
    def test_logged_onsets_with_short_intervals(self):
        timestamps = [
            3_793_333, 4_000_000, 4_040_000, 4_273_333, 4_513_333,
            4_760_000, 5_000_000, 5_180_000, 5_253_333, 5_306_667,
        ]
        self.assertEqual(
            note_values(timestamps, 150.0, (3, 4, 5), offset_ms=3772),
            [
                Fraction(3, 5),
                Fraction(1, 15),
                Fraction(7, 12),
                Fraction(11, 20),
                Fraction(7, 10),
                Fraction(1, 2),
                Fraction(1, 2),
                Fraction(1, 6),
                Fraction(2, 15),
            ],
        )

    def test_debug_log_includes_onsets_at_same_quantized_position(self):
        log = []
        notes = note_values([0, 125_001, 374_999, 900_000], 120, (2,), debug_log=log)
        self.assertEqual(notes, [Fraction(1, 2), Fraction(0), Fraction(3, 2)])
        text = "\n".join(log)
        self.assertIn("timestamps_us=[0, 125001, 374999, 900000]", text)
        self.assertIn("bpm=120, denominators=(2,), offset_ms=0", text)
        self.assertIn("possible_note_values=[Fraction", text)
        self.assertIn("note_index=2, onset_us=374999, duration_us=374999", text)
        self.assertIn("position_beats=1/2", text)
        self.assertIn("note_value=Fraction(0, 1), position_beats=1/2", text)
        self.assertEqual(log[-1], f"note_values result={notes!r}")

    def test_debug_log_includes_all_successful_values(self):
        log = []
        notes = note_values([0, 250_000, 1_500_000], 120, (2,), debug_log=log)
        self.assertEqual(log[-1], f"note_values result={notes!r}")
        self.assertEqual(notes, [Fraction(1, 2), Fraction(5, 2)])

    def test_empty_or_single_onset_has_no_duration(self):
        for timestamps in ([], [100_000]):
            with self.subTest(timestamps=timestamps):
                self.assertEqual(note_values(timestamps, 120, (2,)), [])

    def test_first_onset_rounds_to_zero_without_being_appended(self):
        log = []
        self.assertEqual(
            note_values([100_000, 250_000], 120, (2,), debug_log=log),
            [Fraction(1, 2)],
        )
        text = "\n".join(log)
        self.assertIn("note_index=0, onset_us=100000, duration_us=100000", text)
        self.assertIn("rounded_remainder=0, position_beats=0", text)

    def test_first_retained_onset_must_round_to_zero(self):
        for timestamps, offset_ms in (
            ([150_000], 0),
            ([150_000, 400_000], 0),
            ([0, 950_000, 1_200_000], 800),
        ):
            with self.subTest(timestamps=timestamps, offset_ms=offset_ms):
                log = []
                with self.assertRaisesRegex(ValueError, "First onset duration must round to zero"):
                    note_values(timestamps, 120, (2,), offset_ms, debug_log=log)
                self.assertIn("ERROR: First onset duration must round to zero.", "\n".join(log))

    def test_returns_differences_between_consecutive_positions(self):
        self.assertEqual(
            note_values([0, 250_000, 750_000], 120, (2,)),
            [Fraction(1, 2), Fraction(1, 1)],
        )

    def test_chooses_nearest_and_shorter_value_on_tie(self):
        for duration, expected in (
            (125_001, Fraction(1, 2)),
            (300_000, Fraction(1, 2)),
            (375_000, Fraction(1, 2)),
            (400_000, Fraction(1, 1)),
        ):
            with self.subTest(duration=duration):
                self.assertEqual(note_values([0, duration], 120, (2,)), [expected])

    def test_allows_duration_that_rounds_to_zero(self):
        for duration in (0, 124_999, 125_000):
            with self.subTest(duration=duration):
                self.assertEqual(note_values([0, duration], 120, (2,)), [Fraction(0)])

    def test_allows_onsets_at_same_quantized_position(self):
        self.assertEqual(
            note_values([0, 125_001, 374_999], 120, (2,)),
            [Fraction(1, 2), Fraction(0)],
        )

    def test_two_beats_and_longer_durations(self):
        for duration, expected in (
            (1_000_000, Fraction(2, 1)),
            (1_250_000, Fraction(5, 2)),
            (1_900_000, Fraction(4, 1)),
            (2_000_000, Fraction(4, 1)),
            (3_300_000, Fraction(13, 2)),
        ):
            with self.subTest(duration=duration):
                self.assertEqual(note_values([0, duration], 120, (2,)), [expected])

    def test_offset_in_milliseconds_filters_earlier_onsets(self):
        timestamps = [0, 250_000, 750_000, 1_000_000]
        self.assertEqual(
            note_values(timestamps, 120, (2,), offset_ms=250),
            [Fraction(1, 1), Fraction(1, 2)],
        )
        self.assertEqual(note_values(timestamps, 120, (2,), offset_ms=1001), [])

    def test_quantized_positions_preserve_total_over_complete_beats(self):
        for interval in (300_000, 450_000):
            with self.subTest(interval=interval):
                notes = note_values([i * interval for i in range(11)], 120, (2,))
                self.assertEqual(len(notes), 10)
                self.assertEqual(sum(notes), Fraction(10 * interval, 500_000))

    def test_rounding_error_does_not_accumulate(self):
        beat_us = 60_000_000 / 137
        timestamps = [round(i * beat_us / 2) for i in range(101)]
        # Just below the midpoint between the next half-beat and full beat.
        timestamps.append(round(50 * beat_us + 0.75 * beat_us - 3))
        notes = note_values(timestamps, 137, (2,))
        self.assertEqual(notes, [Fraction(1, 2)] * 101)
        self.assertEqual(sum(notes), Fraction(101, 2))

    def test_positions_are_anchored_to_offset(self):
        log = []
        notes = note_values([0, 900_000, 1_200_000, 1_500_000, 1_800_000],
                            120, (2,), offset_ms=800, debug_log=log)
        self.assertEqual(notes, [Fraction(1), Fraction(1, 2), Fraction(1, 2)])
        self.assertIn("anchor_us=800000", "\n".join(log))

    def test_default_offset_anchors_positions_to_file_start(self):
        notes = note_values([100_000, 400_000, 650_000], 120, (2,))
        self.assertEqual(notes, [Fraction(1), Fraction(1, 2)])

    def test_positions_include_complete_beats_for_long_notes(self):
        notes = note_values([0, 2_000_000, 5_300_000, 5_600_000, 5_900_000],
                            120, (2,))
        self.assertEqual(notes, [Fraction(4), Fraction(13, 2), Fraction(1, 2), Fraction(1)])

    def test_differences_between_positions_crossing_beats(self):
        notes = note_values([0, 166_667, 625_000, 1_625_000], 120, (3, 4))
        self.assertEqual([(note.numerator, note.denominator) for note in notes],
                         [(1, 3), (11, 12), (2, 1)])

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
