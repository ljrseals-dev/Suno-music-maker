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

    def test_c13_substitutions_change_generated_harmony_and_are_reported(self):
        composer = ContinuousComposer(
            self.config(), segment_bars=8,
            harmonic_substitution_probability=1.0,
            enable_voice_leading=True,
        )
        song = composer.generate_finite(32)
        history = composer.state.arrangement_state["harmonic_substitution_history"]
        self.assertGreater(len(history), 0)
        self.assertTrue(all(item["rule"] for item in history))
        self.assertTrue(any(
            (chord.root_pc, chord.quality) !=
            (item["source_root_pc"], item["source_quality"])
            for chord, item in zip(song.chords, history)
        ))
        self.assertIn("last_piano_voicing", composer.state.instrument_states)
        self.assertTrue(song.provenance["voice_leading_optimization"])
        self.assertEqual(len(song.provenance["harmonic_substitution_history"]), len(history))

    def test_c13_harmony_and_voice_leading_checkpoint_resume_is_exact(self):
        config = self.config()
        options = {
            "segment_bars": 8,
            "harmonic_substitution_probability": 0.7,
            "enable_voice_leading": True,
        }
        expected_engine = ContinuousComposer(config, **options)
        expected = [expected_engine.generate_segment() for _ in range(8)]
        first = ContinuousComposer(config, **options)
        actual = [first.generate_segment() for _ in range(4)]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "c13-state.json"
            first.checkpoint(str(path))
            resumed = ContinuousComposer.resume_from_checkpoint(
                config, str(path), **options
            )
            actual.extend(resumed.generate_segment() for _ in range(4))
        self.assertEqual(
            [part.event_fingerprint() for part in actual],
            [part.event_fingerprint() for part in expected],
        )
        self.assertEqual(
            resumed.state.arrangement_state["harmonic_substitution_history"],
            expected_engine.state.arrangement_state["harmonic_substitution_history"],
        )
        self.assertEqual(resumed.state.rng_state, expected_engine.state.rng_state)

    def test_c13_harmonic_options_are_validated(self):
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), harmonic_substitution_probability=1.1)
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), harmonic_substitution_probability=True)
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), enable_voice_leading=1)

    def test_global_modulation_changes_generated_chords_and_instrument_notes(self):
        schedule = [{
            "bar": 8, "key": "G", "mode": "major",
            "phrase_position": 0, "decision_seed": 2026,
        }]
        composer = ContinuousComposer(self.config(), segment_bars=8,
                                      modulation_schedule=schedule)
        song = composer.generate_finite(16)
        self.assertEqual((composer.state.current_key, composer.state.current_mode), ("G", "major"))
        self.assertEqual(song.provenance["final_key"], "G")
        self.assertEqual(song.provenance["final_mode"], "major")
        self.assertEqual(len(song.provenance["modulation_history"]), 1)
        g_major = {7, 9, 11, 0, 2, 4, 6}
        post_modulation = [chord for chord in song.chords if chord.start >= 8 * self.config().ticks_per_bar]
        self.assertEqual(len(post_modulation), 8)
        self.assertTrue(all(chord.root_pc in g_major for chord in post_modulation))
        post_notes = [note for track in song.tracks for note in track.notes
                      if note.start >= 8 * self.config().ticks_per_bar and note.channel not in (6, 9)]
        self.assertTrue(post_notes)
        self.assertTrue(all(note.pitch % 12 in g_major for note in post_notes))
        scheduled = composer.scheduler.to_dict()["events"]
        categories = {event["kind"] for event in scheduled}
        self.assertTrue({"NOTE_ON", "NOTE_OFF", "CHORD_CHANGE", "SECTION_CHANGE", "MODULATION"} <= categories)
        self.assertEqual(len({event["event_id"] for event in scheduled}), len(scheduled))

    def test_modulated_checkpoint_resume_matches_uninterrupted_output(self):
        schedule = [{
            "bar": 8, "key": "G", "mode": "major",
            "phrase_position": 0, "decision_seed": 77,
        }]
        config = self.config()
        options = {"segment_bars": 8, "modulation_schedule": schedule}
        uninterrupted = ContinuousComposer(config, **options)
        expected = [uninterrupted.generate_segment() for _ in range(4)]
        first = ContinuousComposer(config, **options)
        actual = [first.generate_segment()]
        with tempfile.TemporaryDirectory() as temp:
            checkpoint = Path(temp) / "modulated-state.json"
            first.checkpoint(str(checkpoint))
            resumed = ContinuousComposer.resume_from_checkpoint(
                config, str(checkpoint), **options,
            )
            actual.extend(resumed.generate_segment() for _ in range(3))
        self.assertEqual(
            [segment.event_fingerprint() for segment in actual],
            [segment.event_fingerprint() for segment in expected],
        )
        self.assertEqual(
            resumed.c13_context.modulation_history,
            uninterrupted.c13_context.modulation_history,
        )
        self.assertEqual(resumed.state.current_key, "G")
        self.assertEqual(resumed.state.current_mode, "major")
        self.assertEqual(resumed.state.rng_state, uninterrupted.state.rng_state)
        self.assertEqual(
            resumed.state.arrangement_state["scheduler_state"],
            uninterrupted.state.arrangement_state["scheduler_state"],
        )

    def test_modulation_schedule_rejects_unordered_or_invalid_transitions(self):
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), modulation_schedule=[
                {"bar": 8, "key": "G", "mode": "major"},
                {"bar": 7, "key": "D", "mode": "major"},
            ])
        with self.assertRaises(ValueError):
            ContinuousComposer(self.config(), modulation_schedule=[
                {"bar": 8, "key": "G", "mode": "unsupported"},
            ])

    def test_modulation_emits_midi_key_signature_metadata(self):
        schedule = [{"bar": 8, "key": "G", "mode": "major", "decision_seed": 3}]
        composer = ContinuousComposer(self.config(), segment_bars=8,
                                      modulation_schedule=schedule)
        song = composer.generate_finite(16)
        self.assertEqual([(event.tick, event.key, event.mode) for event in song.key_signatures],
                         [(0, "C", "natural_minor"), (8 * self.config().ticks_per_bar, "G", "major")])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "modulated.mid"
            write_midi(song, path)
            parsed = read_midi(path)
        signatures = [event for event in parsed.tracks[0]["events"]
                      if event["type"] == "key_signature"]
        self.assertEqual(len(signatures), 2)
        self.assertEqual(signatures[0], {
            "tick": 0, "type": "key_signature", "sharps_flats": -3, "mode": "minor",
        })
        self.assertEqual(signatures[1], {
            "tick": 8 * self.config().ticks_per_bar, "type": "key_signature",
            "sharps_flats": 1, "mode": "major",
        })

    def test_32_64_128_bar_modulated_checkpoint_continuation(self):
        config = self.config()
        for total_bars in (32, 64, 128):
            schedule = [
                {"bar": 8, "key": "G", "mode": "major", "phrase_position": 3, "decision_seed": 8008},
                {"bar": 24, "key": "E", "mode": "natural_minor", "phrase_position": 3, "decision_seed": 2424},
            ]
            if total_bars >= 64:
                schedule.append({"bar": 40, "key": "C", "mode": "major",
                                 "phrase_position": 3, "decision_seed": 4040})
            if total_bars >= 128:
                schedule.extend([
                    {"bar": 72, "key": "D", "mode": "dorian",
                     "phrase_position": 3, "decision_seed": 7272},
                    {"bar": 96, "key": "F", "mode": "major",
                     "phrase_position": 3, "decision_seed": 9696},
                ])
            with self.subTest(bars=total_bars):
                uninterrupted = ContinuousComposer(
                    config, segment_bars=8, modulation_schedule=schedule,
                )
                expected_parts = [
                    uninterrupted.generate_segment(8)
                    for _ in range(total_bars // 8)
                ]
                segmented = ContinuousComposer(
                    config, segment_bars=16, modulation_schedule=schedule,
                )
                actual_parts = [segmented.generate_segment(16)]
                with tempfile.TemporaryDirectory() as temp:
                    checkpoint = Path(temp) / f"modulated-{total_bars}.json"
                    segmented.checkpoint(str(checkpoint))
                    resumed = ContinuousComposer.resume_from_checkpoint(
                        config, str(checkpoint), segment_bars=8,
                        modulation_schedule=schedule,
                    )
                    actual_parts.extend(
                        resumed.generate_segment(8)
                        for _ in range((total_bars - 16) // 8)
                    )
                expected_notes = tuple(note for part in expected_parts for note in part.notes)
                actual_notes = tuple(note for part in actual_parts for note in part.notes)
                expected_chords = tuple(chord for part in expected_parts for chord in part.chords)
                actual_chords = tuple(chord for part in actual_parts for chord in part.chords)
                self.assertEqual(actual_notes, expected_notes)
                self.assertEqual(actual_chords, expected_chords)
                self.assertEqual(resumed.state.to_dict(), uninterrupted.state.to_dict())
                self.assertEqual(
                    resumed.c13_context.modulation_history,
                    uninterrupted.c13_context.modulation_history,
                )
                self.assertEqual(len(resumed.c13_context.modulation_history),
                                 len(schedule))

    def test_modulated_midi_with_independent_mido_parser(self):
        import mido

        schedule = [{"bar": 8, "key": "G", "mode": "major", "decision_seed": 1818}]
        composer = ContinuousComposer(self.config(), segment_bars=8,
                                      modulation_schedule=schedule)
        song = composer.generate_finite(16)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "independent-roundtrip.mid"
            write_midi(song, path)
            parsed = mido.MidiFile(str(path))

        conductor = parsed.tracks[0]
        absolute = 0
        key_events = []
        for message in conductor:
            absolute += message.time
            if message.type == "key_signature":
                key_events.append((absolute, message.key))
        self.assertEqual(key_events, [
            (0, "Cm"), (8 * self.config().ticks_per_bar, "G"),
        ])

        expected = sorted(
            (note.start, note.duration, note.pitch, note.velocity, note.channel)
            for track in song.tracks for note in track.notes
        )
        actual = []
        for midi_track in parsed.tracks[1:]:
            absolute = 0
            active = {}
            for message in midi_track:
                absolute += message.time
                if message.type == "note_on" and message.velocity > 0:
                    key = (message.channel, message.note)
                    active.setdefault(key, []).append((absolute, message.velocity))
                elif message.type == "note_off" or (message.type == "note_on" and message.velocity == 0):
                    key = (message.channel, message.note)
                    starts = active.get(key, [])
                    self.assertTrue(starts, f"unmatched note-off: {message}")
                    start, velocity = starts.pop(0)
                    actual.append((start, absolute - start, message.note, velocity, message.channel))
        self.assertEqual(sorted(actual), expected)

if __name__ == "__main__":
    unittest.main()
