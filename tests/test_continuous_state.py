import json
import random
import tempfile
import unittest
from pathlib import Path

from suno_music_maker.composition.state import CompositionState
from suno_music_maker.composition.timing import (
    BeatPosition, BarPosition, TempoChange, TempoMap, TimeSignatureChange,
    TimeSignatureMap, Tick, TickRange, MusicalDuration,
)


class TickTimingTests(unittest.TestCase):
    def test_tick_and_beat_conversion_is_exact(self):
        tempo = TempoMap()
        self.assertEqual(tempo.beats_to_ticks(BeatPosition(3).beat), Tick(2880))
        self.assertEqual(tempo.ticks_to_beats(2880), BeatPosition(3))
        self.assertEqual(TickRange(Tick(120), Tick(600)).duration, MusicalDuration(480))

    def test_tempo_map_integrates_piecewise_without_float_accumulation(self):
        tempo = TempoMap((TempoChange(0, 500_000), TempoChange(1920, 1_000_000)))
        self.assertEqual(tempo.ticks_to_seconds(2880), 3 / 2)
        self.assertEqual(tempo.seconds_to_ticks("1.5"), Tick(2880))
        self.assertEqual(tempo.seconds_to_ticks("1"), Tick(1920))

    def test_variable_time_signatures_map_bars_and_beats(self):
        meter = TimeSignatureMap((
            TimeSignatureChange(0, 4, 4),
            TimeSignatureChange(7680, 3, 4),
        ))
        position = meter.ticks_to_bars(8640)
        self.assertEqual(position, BarPosition(2, 1))
        self.assertEqual(meter.bars_to_ticks(position), Tick(8640))
        self.assertEqual(meter.signature_at(7680), (3, 4))

    def test_invalid_meter_change_inside_bar_is_rejected(self):
        with self.assertRaises(ValueError):
            TimeSignatureMap((TimeSignatureChange(0, 4, 4), TimeSignatureChange(4000, 3, 4)))

    def test_negative_and_invalid_tick_values_are_rejected(self):
        with self.assertRaises(ValueError):
            Tick(-1)
        with self.assertRaises(ValueError):
            TickRange(Tick(20), Tick(10))


class CompositionCheckpointTests(unittest.TestCase):
    def test_checkpoint_restores_exact_random_stream(self):
        rng = random.Random(20261220)
        for _ in range(13):
            rng.random()
        state = CompositionState.capture_rng(
            20261220, rng, current_tick=15360, current_bar=16,
            current_section="verse", current_key="C", current_mode="natural_minor",
            current_tempo=82, markov_model_ids=["macro-v1", "micro-v1"],
            instrument_states={"bass": {"last_pitch": 36}},
            pending_events=[{"tick": 16000, "pitch": 48}],
        )
        expected = [rng.random() for _ in range(32)]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.json"
            state.checkpoint(path)
            restored = CompositionState.load_state(path)
            actual = [restored.resume().random() for _ in range(1)]
            replay = restored.resume()
            actual = [replay.random() for _ in range(32)]
        self.assertEqual(actual, expected)

    def test_checkpoint_rejects_unknown_schema_and_malformed_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.json"
            path.write_text(json.dumps({"schema": "unknown"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                CompositionState.load_state(path)
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ValueError):
                CompositionState.load_state(path)

    def test_checkpoint_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "real.json"
            target.write_text("{}", encoding="utf-8")
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable on this platform")
            with self.assertRaises(ValueError):
                CompositionState.load_state(link)


if __name__ == "__main__":
    unittest.main()
