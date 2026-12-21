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

Dedicated 32-, 64-, and 128-bar modulated uninterrupted-versus-resumed tests
are implemented. They compare complete note/chord streams, final serialized
CompositionState, and modulation history across a 16-bar checkpoint and a
different post-resume segment size.

GitHub Actions run 50698287499 on commit
23320ab69311c77a794f3e07035b06078822e92c passed on Python 3.10 and Python 3.12,
including the 32/64/128-bar modulation continuation matrix. Final-head CI
after the additional Mido parser test is still pending.

Independent MIDI/event-stream equivalence beyond the focused Mido note and key
signature assertions, and cross-version checkpoint fixture verification,
remain open.
