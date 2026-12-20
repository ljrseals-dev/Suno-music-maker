# Suno Style Music Maker (Personal Use)

Offline production pack + ready-to-paste Suno Custom prompts.

## Contents
- `pack/` – Suno Universal Production Pack v5.0 (Bootstrap, Production Guide, Genres, Instruments, Theory, Structure, Examples)
- `songs/` – Example Custom fields ready for Suno

## How to use
1. Open Suno → Custom / Advanced mode
2. Copy **Style** into the Style field
3. Copy **Lyrics** into the Lyrics field
4. Leave Exclude blank unless needed
5. Generate

## License / Terms
The production pack is for **personal, non-commercial use only** (see pack/00_README.md).  
Do not redistribute the pack itself. Generated songs follow Suno’s terms.

## Classic Soul Ballad example
See `songs/classic-soul-ballad.txt` for a complete Style + Lyrics pair.


## Offline developer toolkit (SMM-01)

The repository now also contains an independently authored Python core under `src/suno_music_maker/`. It is separate from the personal-use production pack above.

Install and run:

```bash
python -m pip install .
suno-music-maker compile examples/project.example.json
suno-music-maker inspect-wav ./your-audio.wav
suno-music-maker verify-checkpoint ./MSD_musicnn_optimized_fp16.pt
```

The compiler creates deterministic Style/Lyrics/Exclude fields from a project JSON file. WAV inspection reads local PCM metadata only. Checkpoint verification checks the documented SHA-256; safe tensor loading requires PyTorch with `weights_only=True` and does not provide a MusicNN forward-pass or accuracy guarantee.

See [the ecosystem integration map](docs/ECOSYSTEM_INTEGRATION.md), [the integration manifest](docs/INTEGRATION_MANIFEST.json), [the SMM-01 delivery report](docs/PR_01_REPORT.md), and [the exhaustive next-stage engineering prompt](docs/MASTER_AUTONOMOUS_BUILD_PROMPT.md).

The personal-use pack remains subject to its existing non-commercial, non-redistribution terms. The new toolkit does not bundle or read those files.
