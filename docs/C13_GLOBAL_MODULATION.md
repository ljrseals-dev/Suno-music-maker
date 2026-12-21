# C13-02 Global Modulation Engine

## Scope and status

This document describes the deterministic modulation planner introduced in
C13-02. It plans a transition against the existing `C13CompositionContext`
and applies the result through that context's versioned `modulate()` API.
It does not create a competing composition state.

## Planning contract

`ModulationEngine.plan()` validates the destination key and mode, composition
position, phrase position, and desired tension. A stable SHA-256-derived seed
is used when no explicit decision seed is supplied. Candidate strategies are
selected deterministically, with phrase-boundary and tension preferences.

The returned immutable `ModulationEvent` records source and destination tonal
centers, strategy, pivot/preparation/resolution chord descriptions, bar and
phrase positions, and the decision seed. `apply()` rejects stale plans and
records the transition in the bounded context modulation history.

## Musical representation

A pivot plan identifies a common-scale triad. Dominant preparation identifies
the dominant-seventh preparation of the destination. The resolution chord is
built on the destination tonic with quality appropriate to its mode. The
planner records actual pitch classes in each chord descriptor; it does not
claim MIDI integration merely from this plan.

## ContinuousComposer integration

ContinuousComposer accepts an optional `modulation_schedule` argument. Each
entry identifies a zero-based bar, destination key and mode, and may include
phrase position, desired tension, and an explicit decision seed. The schedule
is validated for supported modes, bounded length, and strictly increasing
bar positions. It participates in the composer configuration fingerprint.

Example:

```python
schedule = [
    {"bar": 8, "key": "G", "mode": "major", "phrase_position": 3},
    {"bar": 24, "key": "E", "mode": "natural_minor", "phrase_position": 3},
]
composer = ContinuousComposer(config, modulation_schedule=schedule)
song = composer.generate_finite(32)
```

At each scheduled bar, the planner updates the shared C13 context and legacy
CompositionState tonal fields before harmony and instrument notes are generated.
The active scale is recalculated. Chord roots and triad qualities are derived
from that active scale, and applicable piano, bass, lead, guitar and pad
generators use the new harmony. The applied transition is included in the
modulation history and scheduler event stream. Song provenance records the
initial/final tonal centers and complete bounded transition records.

MIDI export emits a key-signature meta event for the initial key and each
modulation. The full mode is retained in Song provenance because SMF key
signature metadata represents major/minor only.

## Current acceptance boundaries

The schedule-driven path and checkpoint continuation are implemented and
focused tests exist for actual generated note/chord changes. CI evidence for
the dedicated 32/64/128-bar modulation continuation matrix is pending.
The planner does not yet implement a full scored chord-progression bridge
with audible preparation bars for every strategy; the current generated
harmony switches to the destination scale at the scheduled bar. A third-party
MIDI parser, full discrepancy report, CLI commands, and external playback
validation remain open.
