# Voice leading (C12)

optimize_voice_leading performs deterministic bounded candidate search over ascending chord voicings in a MIDI register. Dynamic programming minimizes total movement, rewards common tones, enforces a configurable transition-leap budget where possible and uses stable lexical tie-breaking.

The candidate set is bounded to 128 voicings per chord to keep search cost controlled. The algorithm is a deterministic symbolic optimizer, not a complete SATB counterpoint solver. It does not yet optimize bass, piano, pads and guitar together inside ContinuousComposer. Standalone utility tests are present; full arrangement integration remains PARTIALLY IMPLEMENTED.
