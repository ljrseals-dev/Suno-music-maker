"""Offline discovery of local tools and optional Python capabilities."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import importlib.util
import platform
import shutil
import sys
from typing import Iterable

@dataclass(frozen=True)
class Probe:
    name: str
    available: bool
    path: str | None
    purpose: str
    required_for: tuple[str, ...] = ()

EXECUTABLES = {
    "ffmpeg": ("audio decoding/transcoding", ("optional audio formats",)),
    "ffprobe": ("audio stream metadata", ("optional audio formats",)),
    "sox": ("audio processing utilities", ("optional DSP workflows",)),
    "fluidsynth": ("SoundFont-based MIDI rendering", ("MIDI preview",)),
    "timidity": ("MIDI rendering", ("MIDI preview",)),
    "espeak-ng": ("local speech synthesis", ("synthetic voice preview",)),
}
PYTHON_MODULES = {
    "numpy": ("numerical arrays", ("audio feature extraction",)),
    "scipy": ("signal processing", ("DSP and feature extraction",)),
    "soundfile": ("audio file decoding", ("non-WAV audio intake",)),
    "librosa": ("music/audio analysis", ("advanced audio features",)),
    "torch": ("tensor runtime", ("MusicNN inference",)),
    "torchaudio": ("audio transforms", ("model-specific preprocessing",)),
}

def _probe_executable(name: str, purpose: str, required_for: tuple[str, ...]) -> Probe:
    path = shutil.which(name)
    return Probe(name, path is not None, path, purpose, required_for)

def _probe_module(name: str, purpose: str, required_for: tuple[str, ...]) -> Probe:
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError):
        spec = None
    return Probe(name, spec is not None, None if spec is None else str(spec.origin), purpose, required_for)

def discover_toolchains(*, executable_names: Iterable[str] | None = None,
                        module_names: Iterable[str] | None = None) -> dict:
    """Return a local-only inventory; never installs packages or contacts a network."""
    executables = EXECUTABLES if executable_names is None else {
        key: EXECUTABLES.get(key, ("user-requested executable", ())) for key in executable_names
    }
    modules = PYTHON_MODULES if module_names is None else {
        key: PYTHON_MODULES.get(key, ("user-requested Python module", ())) for key in module_names
    }
    exe_probes = [_probe_executable(n, *meta) for n, meta in executables.items()]
    mod_probes = [_probe_module(n, *meta) for n, meta in modules.items()]
    module_map = {p.name: p.available for p in mod_probes}
    exe_map = {p.name: p.available for p in exe_probes}
    return {
        "schema": "suno-music-maker.toolchain-report.v1",
        "network_accessed": False,
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
            "supported": sys.version_info >= (3, 10),
        },
        "platform": {"system": platform.system(), "machine": platform.machine()},
        "executables": [asdict(p) for p in exe_probes],
        "python_modules": [asdict(p) for p in mod_probes],
        "capabilities": {
            "core_project_and_prompt": sys.version_info >= (3, 10),
            "pcm_wav_metadata": True,
            "advanced_audio_dsp_candidate": any(module_map.get(n, False) for n in ("numpy", "scipy", "librosa")),
            "musicnn_runtime_candidate": module_map.get("torch", False),
            "midi_preview_candidate": exe_map.get("fluidsynth", False) or exe_map.get("timidity", False),
            "speech_preview_candidate": exe_map.get("espeak-ng", False),
        },
        "interpretation": "Discovery is not proof of license, model, interface, quality, or runtime readiness.",
    }
