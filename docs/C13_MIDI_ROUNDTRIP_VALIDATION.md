# C13-02 MIDI Round-Trip Validation

## Current coverage

The tests write a modulated MIDI file, reopen it through read_midi, and inspect
the initial and destination key-signature meta events. Existing tests reopen
multitrack MIDI and inspect parsed note tracks.

## Acceptance gap

The current suite does not yet produce the complete discrepancy report
required by C13-02. A comprehensive comparison must cover track/instrument
identity, pitch, velocity, duration, absolute tick, same-tick ordering, tempo,
meter, key signature, and section boundary. read_midi is a separate parser
from the scheduler but is maintained by this repository; it is not a
third-party independent MIDI implementation.

A test-only optional dependency on Mido has now been added. The new integration
test parses the exported modulated file through Mido (not read_midi), checks
absolute key-signature event positions and names, reconstructs note-on/note-off
pairs, and compares pitch, velocity, duration, channel, and absolute tick with
the source Song. Final-head CI for this test is pending.

The complete discrepancy report still needs to cover all conductor metadata,
track/program identity, same-tick ordering, section boundaries, and every
possible malformed/edge event.
