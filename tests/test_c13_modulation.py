import unittest

from suno_music_maker.composition.c13 import C13CompositionContext
from suno_music_maker.composition.modulation import ModulationEngine


class ModulationEngineTests(unittest.TestCase):
    def context(self, key="C", mode="major"):
        return C13CompositionContext(seed=20261220, tempo=82, key=key, mode=mode,
                                     ticks_per_bar=3840, current_bar=8,
                                     current_tick=8 * 3840)

    def test_relative_modulation_changes_shared_tonal_context(self):
        context = self.context()
        engine = ModulationEngine()
        event = engine.plan(context, destination_key="A",
                            destination_mode="natural_minor", phrase_position=3)
        engine.apply(context, event)
        self.assertEqual((context.key, context.mode), ("A", "natural_minor"))
        self.assertEqual(context.modulation_history[-1]["event_id"], event.event_id)
        self.assertTrue(context.modulation_history[-1]["transition_chords"])

    def test_parallel_mode_change_is_explicit_and_deterministic(self):
        engine = ModulationEngine()
        left, right = self.context(), self.context()
        first = engine.plan(left, destination_key="C", destination_mode="natural_minor",
                            phrase_position=3, decision_seed=91)
        second = engine.plan(right, destination_key="C", destination_mode="natural_minor",
                             phrase_position=3, decision_seed=91)
        self.assertEqual(first, second)
        self.assertEqual(first.strategy, "parallel")

    def test_pivot_and_dominant_preparation_are_musically_described(self):
        engine = ModulationEngine()
        pivot = engine.plan(self.context(), destination_key="G",
                            destination_mode="major", phrase_position=3, decision_seed=4)
        self.assertIn(pivot.strategy, ("pivot_chord", "relative", "dominant_preparation",
                                       "chromatic", "controlled_abrupt"))
        dominant = engine.plan(self.context(), destination_key="F#",
                               destination_mode="major", phrase_position=1, decision_seed=8)
        if dominant.strategy == "dominant_preparation":
            self.assertEqual(dominant.preparation_chord["quality"], "7")

    def test_stale_plan_and_early_modulation_are_rejected(self):
        engine = ModulationEngine()
        context = self.context()
        event = engine.plan(context, destination_key="G", destination_mode="major")
        context.modulate(tick=context.current_tick, key="D", mode="major",
                         method="direct", transition_chords=[])
        with self.assertRaises(ValueError):
            engine.apply(context, event)
        early = self.context()
        early.current_bar = 0
        with self.assertRaises(ValueError):
            engine.plan(early, destination_key="G", destination_mode="major")


if __name__ == "__main__":
    unittest.main()
