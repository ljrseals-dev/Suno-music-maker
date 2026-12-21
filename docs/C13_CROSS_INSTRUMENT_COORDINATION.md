# C13-02 Cross-Instrument Coordination

## Implemented

A scheduled global key/mode transition updates the authoritative C13 context,
legacy CompositionState tonal fields, and ContinuousComposer's active scale
before the target bar is generated. Piano/electric-piano voicings, bass
root/fifth, lead chord-tone and scale candidates, guitar stabs, and pads
respond to the current chord/scale. Drum/percussion vocabulary remains
non-tonal by design.

The constructor accepts an optional, validated, strictly increasing
modulation_schedule. The new argument is keyword-only and optional, preserving
existing C11/C12 call sites.

## Gaps

A generalized independently replaceable instrument-generator interface
receiving context, scheduler, harmonic/groove/modulation state, and RNG is not
yet implemented. Per-instrument learned model selection and complete
cross-instrument groove/motif event coordination remain open.
