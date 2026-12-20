import tempfile
import unittest
from pathlib import Path

from suno_music_maker.composition.intelligence import (
    DurationModel, RhythmModel, RhythmToken, RhythmTokenizer,
    optimize_voice_leading, plan_modulation, substitute_chord,
    transform_motif, evaluate_symbolic_events,
)
from suno_music_maker.composition.training_intelligence import (
    train_duration_model, train_rhythm_model,
)
from suno_music_maker.composition.core import NoteEvent, Section, ChordEvent, CompositionConfig
from suno_music_maker.composition.continuous import ContinuousComposer


class RhythmIntelligenceTests(unittest.TestCase):
    def test_token_round_trip_and_bar_boundary(self):
        token = RhythmToken(15, 4, 3, "staccato")
        self.assertEqual(RhythmToken.decode(token.encode()), token)
        tokenizer = RhythmTokenizer(grid_ticks=120, bar_ticks=3840)
        fitted = tokenizer.fit_to_bar((RhythmToken(30, 4), RhythmToken(31, 4)))
        self.assertEqual(fitted, (RhythmToken(30, 2), RhythmToken(31, 1)))

    def test_rhythm_training_sampling_and_fingerprint_are_deterministic(self):
        records = [{"sequences": [{
            "track": "Piano", "onsets": [0, 480, 960, 1440],
            "durations": [480, 240, 480, 240],
        }]}]
        model = train_rhythm_model(records, order=2)
        first = model.generate(seed=19, max_events=4)
        second = model.generate(seed=19, max_events=4)
        self.assertEqual(first, second)
        self.assertEqual(model.fingerprint, model.fingerprint)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rhythm.json"
            model.save(path)
            loaded = RhythmModel.load(path)
            self.assertEqual(loaded.fingerprint, model.fingerprint)

    def test_empty_rhythm_training_rejected(self):
        with self.assertRaises(ValueError):
            train_rhythm_model([])


class DurationIntelligenceTests(unittest.TestCase):
    def test_duration_model_trains_predicts_positive_and_round_trips(self):
        records = [{"sequences": [{
            "track": "Bass", "durations": [120, 240, 480, 480],
        }]}]
        model = train_duration_model(records)
        value = model.predict(instrument="bass", seed=42, max_units=16)
        self.assertGreater(value, 0)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "duration.json"
            model.save(path)
            loaded = DurationModel.load(path)
            self.assertEqual(loaded.predict(instrument="bass", seed=42), value)

    def test_missing_instrument_distribution_rejected(self):
        model = DurationModel()
        with self.assertRaises(ValueError):
            model.predict(instrument="guitar", seed=1)


class ContinuousModelIntegrationTests(unittest.TestCase):
    def test_learned_models_drive_continuous_generation_and_resume_exactly(self):
        records = [{"sequences": [{
            "track": "Lead", "onsets": [0, 480, 960, 1440],
            "durations": [240, 480, 240, 960],
        }]}]
        rhythm = train_rhythm_model(records, order=2)
        duration = train_duration_model(records)
        config = CompositionConfig(
            bars=8, tempo=82, key="C", mode="natural_minor",
            style="neo_soul", seed=20261220,
        )
        uninterrupted = ContinuousComposer(
            config, segment_bars=4, rhythm_model=rhythm, duration_model=duration,
        )
        expected = [uninterrupted.generate_segment() for _ in range(2)]
        first = ContinuousComposer(
            config, segment_bars=4, rhythm_model=rhythm, duration_model=duration,
        )
        before = first.generate_segment()
        with tempfile.TemporaryDirectory() as temp:
            checkpoint = Path(temp) / "state.json"
            first.checkpoint(checkpoint)
            resumed = ContinuousComposer.resume_from_checkpoint(
                config, str(checkpoint), segment_bars=4,
                rhythm_model=rhythm, duration_model=duration,
            )
            after = resumed.generate_segment()
        self.assertEqual(before.event_fingerprint(), expected[0].event_fingerprint())
        self.assertEqual(after.event_fingerprint(), expected[1].event_fingerprint())
        self.assertEqual(resumed.state.rng_state, uninterrupted.state.rng_state)

    def test_128_bar_three_stage_checkpoint_continuation_matches(self):
        config = CompositionConfig(
            bars=128, tempo=82, key="C", mode="natural_minor",
            style="neo_soul", seed=20261220,
        )
        uninterrupted = ContinuousComposer(config, segment_bars=128)
        expected = uninterrupted.generate_segment(128)
        staged = ContinuousComposer(config, segment_bars=32)
        first = staged.generate_segment(32)
        with tempfile.TemporaryDirectory() as temp:
            checkpoint = Path(temp) / "state.json"
            staged.checkpoint(checkpoint)
            second_engine = ContinuousComposer.resume_from_checkpoint(
                config, str(checkpoint), segment_bars=32,
            )
            second = second_engine.generate_segment(32)
            second_engine.checkpoint(checkpoint)
            third_engine = ContinuousComposer.resume_from_checkpoint(
                config, str(checkpoint), segment_bars=64,
            )
            third = third_engine.generate_segment(64)
        combined_notes = first.notes + second.notes + third.notes
        combined_chords = first.chords + second.chords + third.chords
        combined_sections = first.sections + second.sections + third.sections
        combined_tempos = first.tempo_events + second.tempo_events + third.tempo_events
        def expand_sections(sections):
            return [(bar, item.name, item.energy, item.density)
                    for item in sections
                    for bar in range(item.start_bar, item.start_bar + item.bars)]
        def canonical_tempos(events):
            result = []
            previous = None
            for event in sorted(events, key=lambda item: item.tick):
                if event.bpm != previous:
                    result.append(event)
                    previous = event.bpm
            return result
        self.assertEqual(combined_notes, expected.notes)
        self.assertEqual(combined_chords, expected.chords)
        self.assertEqual(expand_sections(combined_sections), expand_sections(expected.sections))
        self.assertEqual(canonical_tempos(combined_tempos), canonical_tempos(expected.tempo_events))
        self.assertEqual(third_engine.state.to_dict(), uninterrupted.state.to_dict())

    def test_c11_checkpoint_migrates_with_no_model_fingerprints(self):
        import json
        config = CompositionConfig(bars=4, seed=321)
        original = ContinuousComposer(config)
        legacy = original.state.to_dict()
        legacy["arrangement_state"].pop("rhythm_model_sha256", None)
        legacy["arrangement_state"].pop("duration_model_sha256", None)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "c11-state.json"
            path.write_text(json.dumps(legacy), encoding="utf-8")
            migrated = ContinuousComposer.resume_from_checkpoint(config, str(path))
        self.assertIsNone(migrated.state.arrangement_state["rhythm_model_sha256"])
        self.assertIsNone(migrated.state.arrangement_state["duration_model_sha256"])
        self.assertEqual(migrated.state.current_tick, original.state.current_tick)

    def test_checkpoint_rejects_model_fingerprint_mismatch(self):
        records = [{"sequences": [{"track": "Lead", "onsets": [0, 480],
                                   "durations": [240, 480]}]}]
        rhythm = train_rhythm_model(records, order=1)
        config = CompositionConfig(bars=4, seed=123)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.json"
            ContinuousComposer(config, rhythm_model=rhythm).checkpoint(path)
            other = train_rhythm_model(
                [{"sequences": [{"track": "Lead", "onsets": [0, 960],
                                 "durations": [480, 240]}]}], order=1,
            )
            with self.assertRaises(ValueError):
                ContinuousComposer.resume_from_checkpoint(
                    config, str(path), rhythm_model=other,
                )


class HarmonyAndMotifTests(unittest.TestCase):
    def test_substitutions_are_contextual_and_validated(self):
        self.assertEqual(substitute_chord(0, "maj7", "tritone"), (6, "7"))
        with self.assertRaises(ValueError):
            substitute_chord(0, "maj7", "unknown")

    def test_voice_leading_is_deterministic_and_register_bounded(self):
        chords = [(0, "maj7"), (9, "min7"), (2, "min7"), (7, "7")]
        first = optimize_voice_leading(chords, low=48, high=84)
        second = optimize_voice_leading(chords, low=48, high=84)
        self.assertEqual(first, second)
        self.assertEqual(len(first), len(chords))
        for voicing in first:
            self.assertTrue(all(48 <= pitch <= 84 for pitch in voicing))
            self.assertTrue(all(a < b for a, b in zip(voicing, voicing[1:])))

    def test_modulation_plans_validate_relationship(self):
        plan = plan_modulation(0, 9, method="relative", current_mode="major", target_mode="natural_minor")
        self.assertEqual(plan["to_key_pc"], 9)
        with self.assertRaises(ValueError):
            plan_modulation(0, 5, method="relative")

    def test_motif_transformations(self):
        motif = (2, -1, 3, -2)
        self.assertEqual(transform_motif(motif, "invert"), (-2, 1, -3, 2))
        self.assertEqual(transform_motif(motif, "retrograde"), (-2, 3, -1, 2))
        self.assertEqual(transform_motif(motif, "fragment"), (2, -1))

    def test_objective_metrics_do_not_claim_subjective_quality(self):
        notes = (NoteEvent(0, 240, 60), NoteEvent(240, 240, 64))
        chords = (ChordEvent(0, 960, 0, "maj7", "Cmaj7"),)
        sections = (Section("verse", 0, 1, .5, .5),)
        report = evaluate_symbolic_events(notes, chords, sections, ticks_per_bar=3840)
        self.assertEqual(report["note_count"], 2)
        self.assertIn("not a subjective", report["interpretation"])


if __name__ == "__main__":
    unittest.main()
