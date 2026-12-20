# Rhythm modeling (C12)

RhythmTokenizer maps notes to bar-relative grid units. Each token records onset, duration, velocity bucket and articulation. The default grid is 120 ticks at 960 PPQ and the default 4/4 bar is 3,840 ticks.

RhythmModel trains the existing variable-order Markov engine with additive smoothing, lower-order backoff and temperature sampling. Sampling accepts an explicit seed. Generated tokens are clipped to the current bar; overflow cannot extend into the next bar.

Training uses suno-music-maker models train-rhythm --input MIDI_DIR --order 3 --output MODEL.json. The corpus reader reports rejected files and source SHA-256 values. Training is real only when a local MIDI corpus is supplied and the command succeeds.

Limitations: current corpus features use bar-relative onset positions rather than expressive beat tracking; swing and triplet semantics are not inferred as separate metrical hypotheses. Instrument-specific rhythm vocabularies and shared groove-state conditioning remain future work.
