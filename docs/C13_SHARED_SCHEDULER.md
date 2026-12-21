# C13-02 Shared Scheduler

## Implemented

ContinuousComposer submits every generated instrument note as paired NOTE_ON
and NOTE_OFF events to GlobalEventScheduler. Chord changes, section changes,
tempo changes, and modulation events enter the same segment scheduler.
Stable event IDs are hashes of segment position and event identity. The
scheduler's stable ordering is the source used to reconstruct the segment
note stream, which is then consumed by the existing Song/MIDI pipeline.
After a segment is returned, its queue is drained into CompositionSegment;
the checkpoint stores a versioned empty pending queue. This keeps checkpoint
state independent of the caller's segment size while preserving safe restore
validation. The in-memory composer.scheduler retains the just-completed
segment's ordered event set for inspection.

## Boundaries and gaps

Scheduling is currently segment-scoped, not a persistent live queue spanning
multiple segments. Cancellation/replacement exist on the scheduler API but
are not exposed through ContinuousComposer or CLI. Routing uses channel-based
track IDs and instrument identity in payloads. Instrument entry/exit, groove,
dynamics, and motif events are not yet first-class scheduled categories.
