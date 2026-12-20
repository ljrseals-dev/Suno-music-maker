import unittest

from suno_music_maker.composition.c13 import (
    C13CompositionContext, GlobalEventScheduler, GroovePattern,
    InstrumentModelBinding, ScheduledEvent,
)


class C13ContextTests(unittest.TestCase):
    def test_context_round_trip_and_fingerprint(self):
        groove = GroovePattern(
            "neo-soul-half-time", 120, 3840,
            (0, 240, 480, 960, 1440, 1920, 2400, 2880, 3360),
            (1.0, .3, .6, .8, .4, .9, .3, .7, .2),
            swing=.56, syncopation=.62,
        )
        context = C13CompositionContext(
            seed=20261220, tempo=82, key="C", mode="natural_minor",
            ticks_per_bar=3840, groove=groove,
            instrument_bindings={
                "lead": InstrumentModelBinding("lead", rhythm_sha256="a" * 64),
            },
        )
        restored = C13CompositionContext.from_dict(context.to_dict())
        self.assertEqual(restored.canonical_json(), context.canonical_json())
        self.assertEqual(restored.fingerprint, context.fingerprint)
        self.assertEqual(restored.instrument_bindings["lead"].trained_capabilities, ("rhythm",))

    def test_modulation_updates_global_context_and_records_transition(self):
        context = C13CompositionContext(
            seed=7, tempo=82, key="C", mode="major", ticks_per_bar=3840,
        )
        context.modulate(
            tick=3840, key="A", mode="natural_minor", method="relative",
            transition_chords=[{"root_pc": 7, "quality": "7"}],
        )
        self.assertEqual((context.key, context.mode), ("A", "natural_minor"))
        self.assertEqual(context.modulation_history[0]["tick"], 3840)
        with self.assertRaises(ValueError):
            context.modulate(tick=3840, key="F", mode="major", method="unknown",
                             transition_chords=[])

    def test_invalid_groove_and_mismatched_bar_rejected(self):
        with self.assertRaises(ValueError):
            GroovePattern("bad", 120, 3840, (240, 0), (.5, .5))
        groove = GroovePattern("straight", 120, 3840, (0, 120), (1, .5))
        with self.assertRaises(ValueError):
            C13CompositionContext(1, 80, "C", "major", 1920, groove=groove)

    def test_global_scheduler_stable_order_and_duplicate_rejection(self):
        scheduler = GlobalEventScheduler(max_events=4)
        scheduler.add(ScheduledEvent(120, 2, "bass", "b-on", "note_on", {"pitch": 36}))
        scheduler.add(ScheduledEvent(120, 1, "piano", "p-on", "note_on", {"pitch": 60}))
        scheduler.add(ScheduledEvent(120, 2, "bass", "b-off", "note_off", {"pitch": 36}))
        ordered = scheduler.ordered()
        self.assertEqual([event.event_id for event in ordered], ["p-on", "b-off", "b-on"])
        with self.assertRaises(ValueError):
            scheduler.add(ScheduledEvent(240, 1, "lead", "b-on", "note_on", {}))
        with self.assertRaises(ValueError):
            scheduler.add(ScheduledEvent(240, 1, "lead", "overflow", "note_on", {}))


if __name__ == "__main__":
    unittest.main()
