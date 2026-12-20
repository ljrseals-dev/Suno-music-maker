# Model training and provenance (C12)

The existing bounded MIDI reader accepts Standard MIDI File format 0/1 with PPQ timing and enforces file/track/event limits. It rejects malformed inputs and reports SHA-256 source-file hashes.

Rhythm model schema: smm.rhythm-model.v1. Duration model schema: smm.duration-model.v1.

Both are UTF-8 JSON. No pickle, torch archive or executable deserialization is used. Model files are limited to 16 MiB, regular non-symlink files, and fingerprinted using SHA-256 over canonical JSON. Saves refuse to overwrite existing files.

Commands:
- suno-music-maker models train-rhythm --input training-midi/ --order 3 --output models/rhythm.json
- suno-music-maker models train-duration --input training-midi/ --output models/duration.json
- suno-music-maker models inspect-rhythm --input models/rhythm.json
- suno-music-maker models inspect-duration --input models/duration.json

No training dataset is bundled. A model is not claimed trained until an actual corpus is processed and the command reports a written artifact and fingerprint.
