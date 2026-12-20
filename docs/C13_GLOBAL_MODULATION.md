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

## Explicit limitations

At this stage this module is a functional planning and context-transition
component. ContinuousComposer consumption, shared-scheduler routing, generated
instrument-note retuning, MIDI key-signature encoding, independent MIDI
round-trip comparison, and 32/64/128-bar modulation continuation remain
separate acceptance gates until end-to-end tests demonstrate them.
