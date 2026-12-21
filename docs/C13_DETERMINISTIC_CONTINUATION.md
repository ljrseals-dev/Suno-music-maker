# C13-02 Deterministic Continuation

## Implemented

The optional modulation schedule is included in the composer configuration
fingerprint and checkpoint arrangement state. C13 context, modulation history,
applied modulation event records, the latest segment scheduler snapshot, and
the existing Python RNG state are serialized through CompositionState's
bounded JSON checkpoint format. Resume validates schedule and context
position before continuing.

Focused tests compare uninterrupted and checkpoint-resumed output across a
modulation boundary.

## Not yet verified

Dedicated 32-, 64-, and 128-bar modulation continuation acceptance runs,
independent event-stream/MIDI equivalence reports, and cross-version
checkpoint fixture verification remain NOT RUN.
