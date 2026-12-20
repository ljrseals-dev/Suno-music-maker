# Instrument generation (C12)

C11's shared segment composer emits stable MIDI channels/programs for lead, bass, piano, electric piano, guitar, pads, percussion and drums. Tracks consume common tempo, key/mode, chord, section, energy, density and global tick context.

C12 currently applies trained rhythm and duration models to lead generation. Bass, drums, keys, guitar, pads and percussion still use deterministic procedural rules. Independent learned instrument Markov models, instrument entry/exit transition models and cross-track arrangement optimization are NOT IMPLEMENTED.
