import tempfile
import unittest
from pathlib import Path

from suno_music_maker.composition import (
    CompositionConfig, ContinuousComposer, read_midi, validate_midi, write_midi,
)


class ContinuousCompositionTests(unittest.TestCase):
    def config(self):
        return CompositionConfig(
            bars=64, tempo=82, key="C", mode="natural_minor",
            style="neo_soul", seed=20261220, swing=.56,
            syncopation=.55, harmonic_complexity=.65, melody_density=.55,
        )

    def test_64_bar_checkpoint_resume_matches_uninterrupted_events(self):
        config = self.config()
        uninterrupted = ContinuousComposer(config, segment_bars=8)
        expected = [uninterrupted.generate_segment() for _ in range(8)]

        first_half = ContinuousComposer(config, segment_bars=8)
        before_checkpoint = [first_half.generate_segment() for _ in range(4)]
        with tempfile.TemporaryDirectory() as temp:
            checkpoint = Path(temp) / "composition-state.json"
            first_half.checkpoint(str(checkpoint))
            resumed = ContinuousComposer.resume_from_checkpoint(
                config, str(checkpoint), segment_bars=8,
            )
            after_checkpoint = [resumed.generate_segment() for _ in range(4)]

        actual = before_checkpoint + after_checkpoint
        self.assertEqual(
            [segment.event_fingerprint() for segment in actual],
            [segment.event_fingerprint() for segment in expected],
        )
        self.assertEqual(
            [segment.notes for segment in actual],
            [segment.notes for segment in expected],
        )
        self.assertEqual(
            [segment.chords for segment in actual],
            [segment.chords for segment in expected],
        )
        self.assertEqual(
            [segment.sections for segment in actual],
            [segment.sections for segment in expected],
        )
        self.assertEqual(
            [segment.tempo_events for segment in actual],
            [segment.tempo_events for segment in expected],
        )
        self.assertEqual(resumed.state.rng_state, uninterrupted.state.rng_state)

    def test_finite_song_exports_and_reopens_as_multitrack_midi(self):
        composer = ContinuousComposer(self.config(), segment_bars=8)
        song = composer.generate_finite(16)
        self.assertGreater(len(song.chords), 0)
        self.assertGreaterEqual(len(song.tracks), 5)
        self.assertEqual(len({track.channel for track in song.tracks}), len(song.tracks))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "continuous.mid"
            write_midi(song, path)
            report = validate_midi(path, expected_tracks=len(song.tracks))
            self.assertGreater(report["note_count"], 0)
            parsed = read_midi(path)
            self.assertEqual(parsed.format, 1)
            self.assertEqual(parsed.ticks_per_quarter, 960)

    def test_segment_size_and_event_limits_are_enforced(self):
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), segment_bars=0)
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), max_events_per_segment=0)


if __name__ == "__main__":
    unittest.main()
