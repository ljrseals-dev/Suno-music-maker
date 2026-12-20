# Modulation engine (C12)

plan_modulation validates direct, pivot, dominant, relative, parallel and modal modulation plans and records source/target pitch classes, modes and the selected method.

IMPORTANT: this is a planning utility only. The current ContinuousComposer does not yet schedule pivot-chord or dominant preparation bars, update the global key/mode during a song, emit MIDI key-signature meta events, or migrate all instrument models at a modulation boundary. Do not describe generated compositions as modulating until those events are integrated and tested.
