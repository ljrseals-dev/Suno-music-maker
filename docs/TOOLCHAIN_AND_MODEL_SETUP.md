# Local Toolchains, Optional Models and Setup

## Design boundary

The SMM core targets Python 3.10+ and remains dependency-free. Project, prompt,
theory, arrangement, PCM WAV metadata and provenance workflows must work offline.
Tool discovery is read-only: it does not install packages, download operating-system
packages, models, codecs or voices.

## Bootstrap

On Linux or macOS with Python 3.10 or newer, run:

    sh tools/bootstrap.sh
    .venv/bin/suno-music-maker doctor
    .venv/bin/suno-music-maker models list

On Windows, create a virtual environment with py -3 -m venv .venv, then run
.venv\Scripts\python -m pip install --no-deps --editable .

## Optional local tools

| Tool | Purpose |
|---|---|
| ffmpeg / ffprobe | decoding and stream inspection beyond PCM WAV |
| SoX | DSP command-line utilities |
| FluidSynth / TiMidity | MIDI preview and rendering |
| eSpeak NG | clearly-labelled synthetic speech preview |

Optional Python modules discovered: NumPy, SciPy, SoundFile, librosa, PyTorch and
torchaudio. Discovery means only that a module can be found; it is not a license,
quality, hardware, model, or runtime acceptance test.

## Model registry

models/registry.json is metadata only. No checkpoint or model weights are distributed.
The MSD MusicNN entry is disabled and has unresolved upstream code, weight and data
rights plus runtime-validation gates. The model verifier checks a user-supplied local
file's size and SHA-256; it does not deserialize it.

Do not use unrestricted pickle loading. A hash match does not establish structural
compatibility or correct inference. Install optional packages only after reviewing
licenses, platform support, hardware needs and exact versions. Heavy ML frameworks
must not become core dependencies.

## Host-specific status

Run suno-music-maker doctor --json on the target machine for its actual inventory.
Repository CI does not establish what is installed on a creator's computer. No
host-specific availability is asserted here.
