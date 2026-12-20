# Suno Style Music Maker (Personal Use)

Offline production pack + ready-to-paste Suno Custom prompts.

## Contents
- pack/ – Suno Universal Production Pack v5.0 (Bootstrap, Production Guide, Genres, Instruments, Theory, Structure, Examples)
- songs/ – Example Custom fields ready for Suno

## How to use
1. Open Suno → Custom / Advanced mode
2. Copy Style into the Style field
3. Copy Lyrics into the Lyrics field
4. Leave Exclude blank unless needed
5. Generate

## License / Terms
The production pack is for personal, non-commercial use only (see pack/00_README.md).
Do not redistribute the pack itself. Generated songs follow Suno’s terms.

## Classic Soul Ballad example
See songs/classic-soul-ballad.txt for a complete Style + Lyrics pair.

## Offline developer toolkit

The independently authored Python core lives under src/suno_music_maker/. It is separate
from the personal-use production pack.

Install the core:

    python -m pip install .

Or create an isolated environment with the offline-safe bootstrap:

    sh tools/bootstrap.sh

Music intelligence commands:

    suno-music-maker music analyze ./input.wav
    suno-music-maker music tempo ./input.wav
    suno-music-maker music beats ./input.wav
    suno-music-maker music key ./input.wav
    suno-music-maker music pitch ./input.wav
    suno-music-maker music notes ./input.wav
    suno-music-maker music chords ./input.wav
    suno-music-maker music melody ./input.wav
    suno-music-maker music structure ./input.wav
    suno-music-maker music features ./input.wav
    suno-music-maker music similarity ./reference.wav ./target.wav

See [the music intelligence guide](docs/MUSIC_INTELLIGENCE.md) for algorithms,
provenance, interpretation limits and unsupported analyses.

Audio DSP workbench commands:

    suno-music-maker audio inspect ./input.wav
    suno-music-maker audio analyze ./input.wav
    suno-music-maker audio process ./input.wav ./processed.wav --normalize-peak-dbfs -1

See [the audio DSP guide](docs/AUDIO_DSP.md) for supported PCM formats, processing options,
Python APIs, algorithms and limitations.

Useful commands:

    suno-music-maker compile examples/project.example.json
    suno-music-maker inspect-wav ./your-audio.wav
    suno-music-maker verify-checkpoint ./MSD_musicnn_optimized_fp16.pt
    suno-music-maker doctor
    suno-music-maker models list
    suno-music-maker models verify msd-musicnn-fp16 ./local-checkpoint.pt

The doctor command discovers local tools and optional Python modules. It never installs
software or contacts a network. Model verification checks a local file's size and SHA-256;
it does not deserialize the file or establish model compatibility or inference correctness.

See docs/TOOLCHAIN_AND_MODEL_SETUP.md for setup boundaries and docs/MASTER_AUTONOMOUS_BUILD_PROMPT.md
for the complete SMM-02 implementation specification.

The personal-use pack remains subject to its existing non-commercial,
non-redistribution terms. The developer toolkit does not bundle or read those files.
