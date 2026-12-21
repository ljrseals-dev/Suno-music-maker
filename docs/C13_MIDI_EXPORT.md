# C13-02 MIDI Export

## Implemented

Song carries an optional backward-compatible sequence of KeySignatureEvent
records. ContinuousComposer emits the initial key signature and one at each
applied global modulation. The MIDI writer serializes these as SMF key
signature meta events (0x59); read_midi parses them independently of the
in-memory scheduler. Existing tempo, time-signature, program, note-on, and
note-off export remains in use.

For minor keys the MIDI event uses the relative-major key signature and the
minor flag. MIDI key-signature metadata distinguishes major/minor only.
Dorian, Mixolydian, and other modal identities remain in Song provenance and
modulation history rather than being represented as native MIDI modes.

## Gaps

A complete event-by-event discrepancy report, external DAW interoperability,
and verification of every tempo/meter/key transition remain open.

## Independent parser test

The optional test extra installs Mido in CI. A focused test parses a modulated
export with Mido, checks key-signature positions/names, reconstructs note
pairs, and compares pitch, velocity, duration, channel, and absolute timing
against the generated Song. The final-head CI result is pending.
